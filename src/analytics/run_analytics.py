"""Soumission orchestrée des jobs analytiques A/B sur YARN Lab B (Mission 009).

Enchaîne : préflight mémoire (seuils Mission 007 avec réévaluation documentée
en zone BORDERLINE), copie du jar dans le conteneur maître, soumission YARN de
Job A puis Job B (sorties HDFS neuves, jamais écrasées), collecte des compteurs
Hadoop/YARN et de la mémoire conteneurs observée, validation/réconciliation en
flux des sorties, contrôle indépendant sur échantillon borné, écriture d'un
manifeste de run local et HDFS. Python n'exécute pas le MapReduce : il orchestre
et valide.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.analytics.validate_outputs import (
    HdfsFileSource,
    recompute_sample_from_clean,
    validate_aggregates,
)
from src.ingestion.contracts import DATASET_VERSION, DEFAULT_HDFS_ROOT
from src.ingestion.hdfs_utils import (
    HdfsClient,
    validate_dataset_version,
    validate_hdfs_path,
    validate_run_id,
)

RUNNER_VERSION = "analytics_runner_v1"
HDFS_ROOT = DEFAULT_HDFS_ROOT
CONTAINER = os.environ.get("NYC_HDFS_CONTAINER", "nyc-mobility-lab-master")
RM_REST = "http://127.0.0.1:18088/ws/v1/cluster"
WEBHDFS_URL = os.environ.get("NYC_WEBHDFS_URL", "http://127.0.0.1:19870/webhdfs/v1")
LAB_CONTAINERS = (
    "nyc-mobility-lab-master",
    "nyc-mobility-lab-worker1",
    "nyc-mobility-lab-worker2",
)
JOB_A_CLASS = "org.nycmobility.analytics.JobA"
JOB_B_CLASS = "org.nycmobility.analytics.JobB"
JOB_A_NAME = "nyc-mobility-job-a-demand-performance"
JOB_B_NAME = "nyc-mobility-job-b-od-flows"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run(cmd: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout
    )


def git_value(args: list[str]) -> str | None:
    proc = _run(["git", *args], timeout=30)
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _meminfo() -> dict[str, int]:
    values: dict[str, int] = {}
    with open("/proc/meminfo", "r", encoding="utf-8") as handle:
        for line in handle:
            key, _, rest = line.partition(":")
            parts = rest.split()
            if parts:
                values[key] = int(parts[0]) * 1024  # kB -> bytes
    return values


def _psi() -> dict[str, str]:
    result: dict[str, str] = {}
    for resource in ("cpu", "memory", "io"):
        try:
            text = Path(f"/proc/pressure/{resource}").read_text(encoding="utf-8")
            result[resource] = " | ".join(line.strip() for line in text.splitlines())
        except OSError:
            result[resource] = "not available"
    return result


def _docker_stats(timeout: int = 30) -> list[dict[str, Any]]:
    cmd = ["docker", "stats", "--no-stream", "--format",
           "{{.Name}}|{{.MemUsage}}|{{.CPUPerc}}", *LAB_CONTAINERS]
    proc = _run(cmd, timeout=timeout)
    if proc.returncode != 0:
        return []
    samples = []
    for line in proc.stdout.splitlines():
        parts = line.strip().split("|")
        if len(parts) != 3:
            continue
        name, mem_usage, cpu_perc = parts
        first = mem_usage.split("/")[0].strip()
        match = re.match(r"([0-9.]+)\s*([KMG]i?B)", first)
        mem_mib = None
        if match:
            value = float(match.group(1))
            unit = match.group(2)
            factor = {"KiB": 1 / 1024, "MiB": 1.0, "GiB": 1024.0,
                      "KB": 1 / 1024, "MB": 1.0, "GB": 1024.0}.get(unit)
            if factor:
                mem_mib = round(value * factor, 2)
        cpu = None
        try:
            cpu = float(cpu_perc.strip().rstrip("%"))
        except ValueError:
            pass
        samples.append({
            "container": name,
            "mem_mib": mem_mib,
            "mem_usage_raw": mem_usage.strip(),
            "cpu_percent": cpu,
        })
    return samples


def take_preflight(mem_floor_go_gib: float = 7.5, mem_no_go_gib: float = 6.5) -> dict[str, Any]:
    mem = _meminfo()
    available = mem.get("MemAvailable", 0)
    available_gib = available / (1024 ** 3)
    if available_gib >= mem_floor_go_gib:
        verdict = "GO"
    elif available_gib >= mem_no_go_gib:
        verdict = "BORDERLINE_REASSESSMENT_REQUIRED"
    else:
        verdict = "NO_GO"
    return {
        "timestamp": utc_now(),
        "mem_available_bytes": available,
        "mem_available_gib": round(available_gib, 3),
        "mem_total_bytes": mem.get("MemTotal", 0),
        "mem_free_bytes": mem.get("MemFree", 0),
        "swap_total_bytes": mem.get("SwapTotal", 0),
        "swap_free_bytes": mem.get("SwapFree", 0),
        "thresholds_gib": {"go": mem_floor_go_gib, "no_go_below": mem_no_go_gib},
        "verdict": verdict,
        "psi": _psi(),
        "loadavg": os.getloadavg(),
        "docker_stats": _docker_stats(),
    }


def _query_json(url: str, timeout: int = 15) -> dict[str, Any] | None:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None


def fetch_yarn_app_info(app_id: str | None, job_name: str, started_ms: int) -> dict[str, Any]:
    info: dict[str, Any] = {
        "app_id": app_id,
        "rest_url": None,
        "app": None,
        "tasks_summary": None,
        "tasks_error": None,
        "note": "métriques RM REST indisponibles" if not app_id else None,
    }
    if not app_id:
        apps_payload = _query_json(f"{RM_REST}/apps?applicationTypes=MAPREDUCE")
        if apps_payload:
            candidates = [
                app for app in apps_payload.get("apps", {}).get("app", [])
                if app.get("name") == job_name and int(app.get("startedTime", 0)) >= started_ms - 5000
            ]
            if candidates:
                app_id = candidates[-1].get("id")
                info["app_id"] = app_id
                info["note"] = "app_id retrouvé via RM REST apps"
    if not app_id:
        return info
    url = f"{RM_REST}/apps/{app_id}"
    info["rest_url"] = url
    payload = _query_json(url)
    if payload and "app" in payload:
        info["app"] = payload["app"]
    tasks_url = f"{RM_REST}/apps/{app_id}/tasks"
    tasks = _query_json(tasks_url)
    if tasks and "tasks" in tasks:
        task_list = tasks["tasks"].get("task", [])
        counts: dict[str, int] = {}
        states: dict[str, int] = {}
        for task in task_list:
            ttype = str(task.get("type", "UNKNOWN"))
            counts[ttype] = counts.get(ttype, 0) + 1
            state = str(task.get("state", "UNKNOWN"))
            states[state] = states.get(state, 0) + 1
        info["tasks_summary"] = {
            "total": len(task_list),
            "by_type": counts,
            "by_state": states,
            "source": tasks_url,
        }
    else:
        info["tasks_error"] = "endpoint tasks RM indisponible ou vide"
    return info


COUNTER_LINE = re.compile(r"^\t\t(.+?)\s*=\s*(\d+)\s*$")
GROUP_LINE = re.compile(r"^\t([^\t].*?)\s*$")


def parse_counters(log_text: str) -> dict[str, dict[str, int]]:
    counters: dict[str, dict[str, int]] = {}
    current_group: str | None = None
    for line in log_text.splitlines():
        m = COUNTER_LINE.match(line)
        if m:
            if current_group is None:
                continue
            name, value = m.group(1).strip(), int(m.group(2))
            counters.setdefault(current_group, {})[name] = value
            continue
        g = GROUP_LINE.match(line)
        if g:
            name = g.group(1).strip()
            if name and not name.endswith("="):
                current_group = name
    return counters


def parse_job_ids(log_text: str) -> dict[str, str | None]:
    app_ids = re.findall(r"application_\d+_\d+", log_text)
    job_ids = re.findall(r"job_\d+_\d+", log_text)
    return {
        "application_id": app_ids[-1] if app_ids else None,
        "job_id": job_ids[-1] if job_ids else None,
    }


def _parse_job_final_state(log_text: str) -> str | None:
    if "completed successfully" in log_text:
        return "SUCCEEDED"
    if "Job failed" in log_text or "Job job_" in log_text and "failed" in log_text.lower():
        return "FAILED"
    return None


def submit_hadoop_job(
    *,
    job_class: str,
    job_name: str,
    jar_container_path: str,
    input_dir: str,
    output_dir: str,
    run_id: str,
    dataset_version: str,
    reducers: int,
    log_path: Path,
    extra_conf: dict[str, str] | None = None,
    memory_floor_go_gib: float = 7.5,
    memory_no_go_gib: float = 6.5,
    timeout_seconds: float | None = 7200,
) -> dict[str, Any]:
    started_at = utc_now()
    started_ms = int(time.time() * 1000)
    t0 = time.perf_counter()
    extra_conf = extra_conf or {}
    conf_args = [
        f"-Dmapreduce.job.reduces={reducers}",
        f"-Dmapreduce.job.name={job_name}",
    ] + [f"-D{k}={v}" for k, v in extra_conf.items()]
    cmd = [
        "docker", "exec", "-u", "ubuntu", CONTAINER,
        "hadoop", "jar", jar_container_path, job_class,
        *conf_args, input_dir, output_dir, run_id, dataset_version,
    ]
    preflight = take_preflight(memory_floor_go_gib, memory_no_go_gib)
    stats_samples: list[dict[str, Any]] = []
    host_available_samples: list[int] = []
    stop = threading.Event()

    def sampler() -> None:
        while not stop.wait(5.0):
            try:
                available = _meminfo().get("MemAvailable", 0)
                host_available_samples.append(available)
                samples = _docker_stats(timeout=20)
                if samples:
                    stats_samples.append({
                        "elapsed_seconds": round(time.perf_counter() - t0, 1),
                        "containers": samples,
                    })
            except Exception:  # noqa: BLE001
                pass

    thread = threading.Thread(target=sampler, daemon=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    timed_out = False
    with open(log_path, "wb") as log_handle:
        proc = subprocess.Popen(cmd, stdout=log_handle, stderr=subprocess.STDOUT)
        thread.start()
        try:
            rc = proc.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            rc = proc.returncode
        finally:
            stop.set()
            thread.join(timeout=25)
    wall_seconds = round(time.perf_counter() - t0, 3)
    log_text = log_path.read_text(encoding="utf-8", errors="replace")
    ids = parse_job_ids(log_text)
    counters = parse_counters(log_text)
    final_state = _parse_job_final_state(log_text)
    yarn_info = fetch_yarn_app_info(ids["application_id"], job_name, started_ms)
    peak_by_container: dict[str, dict[str, float | None]] = {}
    for sample in stats_samples:
        for container in sample["containers"]:
            name = container["container"]
            entry = peak_by_container.setdefault(
                name, {"peak_mem_mib": None, "max_cpu_percent": None}
            )
            mem = container.get("mem_mib")
            cpu = container.get("cpu_percent")
            if mem is not None and (entry["peak_mem_mib"] is None or mem > entry["peak_mem_mib"]):
                entry["peak_mem_mib"] = mem
            if cpu is not None and (entry["max_cpu_percent"] is None or cpu > entry["max_cpu_percent"]):
                entry["max_cpu_percent"] = cpu
    return {
        "job_class": job_class,
        "job_name": job_name,
        "command": cmd,
        "input_dir": input_dir,
        "output_dir": output_dir,
        "reducers_requested": reducers,
        "extra_conf": extra_conf,
        "started_at": started_at,
        "completed_at": utc_now(),
        "wall_seconds": wall_seconds,
        "exit_code": rc,
        "log_path": str(log_path),
        "job_id": ids["job_id"],
        "application_id": ids["application_id"],
        "client_final_state": final_state,
        "timed_out": timed_out,
        "timeout_seconds": timeout_seconds,
        "success": rc == 0 and final_state == "SUCCEEDED" and not timed_out,
        "counters": counters,
        "yarn": yarn_info,
        "preflight_before_job": preflight,
        "observed_resources": {
            "samples_count": len(stats_samples),
            "sample_interval_seconds": 5.0,
            "peak_by_container": peak_by_container,
            "host_mem_available_min_bytes": min(host_available_samples) if host_available_samples else None,
            "host_mem_available_min_gib": round(min(host_available_samples) / (1024 ** 3), 3)
            if host_available_samples else None,
            "samples": stats_samples,
            "note": (
                "échantillonnage docker stats et /proc/meminfo toutes les 5 s pendant le job ; "
                "les pics sont des observations ponctuelles, pas des maxima garantis"
            ),
        },
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--dataset-version", default=DATASET_VERSION)
    parser.add_argument("--prep-manifest", type=Path, required=True)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--hdfs-root", default=HDFS_ROOT)
    parser.add_argument("--clean-input", default=None,
                        help="Répertoire HDFS clean (défaut /data/nyc_mobility/clean/yellow_taxi/year=2025)")
    parser.add_argument("--reducers", type=int, default=2)
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=None,
        help="Répertoire des logs de job (défaut : répertoire temporaire privé)",
    )
    parser.add_argument("--job-timeout-seconds", type=float, default=7200.0,
                        help="Délai maximal par job avant arrêt forcé (défaut 7200 s)")
    parser.add_argument("--manifest-local-out", type=Path, default=None)
    parser.add_argument("--clean-local-root", type=Path, default=None,
                        help="Racine locale clean/ conservée pour le contrôle indépendant")
    parser.add_argument("--sample-months", default="2025-01")
    parser.add_argument("--sample-od-days", default="2025-01-01,2025-01-15,2025-01-31")
    parser.add_argument("--accept-borderline", default=None,
                        help="Motif de réévaluation si préflight BORDERLINE")
    parser.add_argument("--extra-conf", action="append", default=[],
                        help="k=v conf Hadoop supplémentaire")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.log_dir is None:
        args.log_dir = Path(tempfile.mkdtemp(prefix="nyc-mobility-analytics-"))
    run_id = args.run_id or (
        f"run_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_m009_c_"
        f"{uuid.uuid4().hex[:6]}"
    )
    run_id = validate_run_id(run_id)
    args.dataset_version = validate_dataset_version(args.dataset_version)
    args.hdfs_root = validate_hdfs_path(args.hdfs_root)
    if args.clean_input is not None:
        args.clean_input = validate_hdfs_path(args.clean_input, "--clean-input")
    started_at = utc_now()
    t_global = time.perf_counter()
    errors: list[str] = []
    manifest: dict[str, Any] = {
        "manifest_type": "analytics_run_manifest",
        "runner_version": RUNNER_VERSION,
        "stage": "mission009_c_analytics",
        "run_id": run_id,
        "dataset_version": args.dataset_version,
        "status": "RUNNING",
        "started_at": started_at,
        "completed_at": None,
        "duration_seconds": None,
        "code": {
            "git_head": git_value(["rev-parse", "HEAD"]),
            "git_status_porcelain": git_value(["status", "--porcelain"]),
        },
        "config": {
            "reducers": args.reducers,
            "extra_conf": args.extra_conf,
            "hdfs_root": args.hdfs_root,
            "clean_input": args.clean_input,
            "jar_path": str(args.jar),
            "sample_months": args.sample_months,
            "sample_od_days": args.sample_od_days,
        },
        "preflight_initial": None,
        "jar": {},
        "preparation": {},
        "jobs": {},
        "validation": {},
        "reconciliation": {},
        "independent_sample": {},
        "outputs": {},
        "resources": {},
        "limits": [],
        "errors": errors,
    }

    client = HdfsClient(container=CONTAINER, webhdfs_url=WEBHDFS_URL)
    try:
        if not args.jar.is_file():
            raise FileNotFoundError(f"Jar introuvable : {args.jar}")
        if not args.prep_manifest.is_file():
            raise FileNotFoundError(f"Manifeste de préparation introuvable : {args.prep_manifest}")
        prep = json.loads(args.prep_manifest.read_text(encoding="utf-8"))
        if prep.get("status") != "SUCCEEDED":
            raise RuntimeError(f"Préparation non SUCCEEDED : {prep.get('status')}")
        manifest["preparation"] = {
            "run_id": prep.get("run_id"),
            "status": prep.get("status"),
            "dataset_version": prep.get("dataset_version"),
            "counts": prep.get("counts"),
            "duplicates": prep.get("duplicates"),
            "reconciliation": prep.get("reconciliation"),
            "local_manifest_path": str(args.prep_manifest),
            "manifest_sha256": sha256_file(args.prep_manifest),
            "hdfs_manifest": prep.get("manifest_persisted"),
        }
        manifest["preflight_initial"] = take_preflight()
        initial_verdict = manifest["preflight_initial"]["verdict"]
        if initial_verdict == "NO_GO":
            raise RuntimeError(f"Préflight NO-GO : MemAvailable={manifest['preflight_initial']['mem_available_gib']} GiB")
        if initial_verdict == "BORDERLINE_REASSESSMENT_REQUIRED":
            if not args.accept_borderline:
                raise RuntimeError(
                    "Préflight BORDERLINE (MemAvailable entre 6.5 et 7.5 GiB) : "
                    "réévaluation explicite requise via --accept-borderline"
                )
            manifest["preflight_initial"]["reassessment"] = args.accept_borderline

        clean_input = args.clean_input or (
            f"{args.hdfs_root}/clean/yellow_taxi/year=2025"
        )
        out_base = f"{args.hdfs_root}/aggregates/{args.dataset_version}/{run_id}"
        job_a_out = f"{out_base}/job_a"
        job_b_out = f"{out_base}/job_b"
        for path in (job_a_out, job_b_out):
            if client.exists(path):
                raise RuntimeError(f"Sortie HDFS déjà existante, refus d'écrasement : {path}")
        if not client.exists(clean_input):
            raise RuntimeError(f"Entrée clean HDFS absente : {clean_input}")
        manifest["config"]["clean_input"] = clean_input
        manifest["outputs"] = {"base_dir": out_base, "job_a_dir": job_a_out, "job_b_dir": job_b_out}

        jar_sha = sha256_file(args.jar)
        jar_container = f"/tmp/nyc-mobility-analytics-{jar_sha[:12]}.jar"
        cp_proc = _run(["docker", "cp", str(args.jar), f"{CONTAINER}:{jar_container}"], timeout=120)
        if cp_proc.returncode != 0:
            raise RuntimeError(f"Copie du jar dans le conteneur échouée : {cp_proc.stderr.strip()}")
        hdfs_jar_dir = f"{args.hdfs_root}/apps"
        client.hdfs_mkdir(hdfs_jar_dir)
        hdfs_jar_path = f"{hdfs_jar_dir}/{args.jar.name}"
        jar_upload = {"status": "ALREADY_PRESENT"}
        if not client.exists(hdfs_jar_path):
            jar_upload = client.upload_from_host(args.jar, hdfs_jar_path)
            jar_upload["status"] = "UPLOADED"
        manifest["jar"] = {
            "local_path": str(args.jar),
            "size_bytes": args.jar.stat().st_size,
            "sha256": jar_sha,
            "container_path": jar_container,
            "hdfs_path": hdfs_jar_path,
            "hdfs_upload": jar_upload,
        }

        extra_conf: dict[str, str] = {}
        for item in args.extra_conf:
            key, sep, value = item.partition("=")
            if not sep:
                raise ValueError(f"--extra-conf attend k=v : {item!r}")
            extra_conf[key] = value

        jobs_report: dict[str, Any] = {}
        for label, job_class, job_name, output_dir in (
            ("job_a", JOB_A_CLASS, JOB_A_NAME, job_a_out),
            ("job_b", JOB_B_CLASS, JOB_B_NAME, job_b_out),
        ):
            log_path = args.log_dir / f"m009_{run_id}_{label}.log"
            try:
                job = submit_hadoop_job(
                    job_class=job_class,
                    job_name=job_name,
                    jar_container_path=jar_container,
                    input_dir=clean_input,
                    output_dir=output_dir,
                    run_id=run_id,
                    dataset_version=args.dataset_version,
                    reducers=args.reducers,
                    log_path=log_path,
                    extra_conf=extra_conf,
                    timeout_seconds=args.job_timeout_seconds,
                )
            except Exception as exc:  # noqa: BLE001
                jobs_report[label] = {
                    "job_class": job_class,
                    "job_name": job_name,
                    "success": False,
                    "error": f"{type(exc).__name__}: {exc}",
                    "log_path": str(log_path),
                }
                manifest["jobs"] = jobs_report
                raise
            jobs_report[label] = job
            manifest["jobs"] = jobs_report
            if not job["success"]:
                raise RuntimeError(
                    f"{label} en échec (rc={job['exit_code']}, final={job['client_final_state']}) ; "
                    f"log={log_path}"
                )

        # Validation en flux HDFS + contrôle indépendant échantillon
        source = HdfsFileSource(client)
        months = [m.strip() for m in args.sample_months.split(",") if m.strip()]
        od_days = [d.strip() for d in args.sample_od_days.split(",") if d.strip()]
        report, collected = validate_aggregates(
            source=source,
            job_a_dir=job_a_out,
            job_b_dir=job_b_out,
            run_id=run_id,
            dataset_version=args.dataset_version,
            expected_valid_rows=int(prep["counts"]["valid_rows"]),
            expected_flagged_rows=int(prep["counts"]["flagged_rows"]),
            sample_months=months,
            sample_od_days=od_days,
        )
        manifest["validation"] = report.to_dict()
        manifest["reconciliation"] = report.reconciliation
        if args.clean_local_root is not None:
            sample_result = recompute_sample_from_clean(args.clean_local_root, collected)
            manifest["independent_sample"] = sample_result
            manifest["validation"]["independent_sample"] = sample_result
        # Taille HDFS des sorties
        output_files = []
        for label, directory in (("job_a", job_a_out), ("job_b", job_b_out)):
            for path in client.list_recursive(directory):
                status = client.status(path)
                if status.get("type") == "FILE":
                    output_files.append({
                        "job": label,
                        "path": path,
                        "size_bytes": int(status["length"]),
                    })
        manifest["outputs"]["files"] = output_files
        manifest["outputs"]["total_size_bytes"] = sum(f["size_bytes"] for f in output_files)
        manifest["limits"] = [
            "Hôte physique unique : topologie Lab B logique (1 master + 2 workers), pas de tolérance de panne physique.",
            "Métriques mémoire conteneurs = observations docker stats toutes les 5 s, pas un maximum garanti.",
            "Validation complète en flux des sorties JSONL ; unicité des clés par partition triée et partitionnement Hadoop déterministe, pas de set global en RAM.",
            "Contrôle indépendant Python/PyArrow limité à un échantillon borné de clean/ (mois/jours listés), pas un recalcul complet 2025.",
            "median_duration_min=null (D-07) : non calculée, non vérifiable par valeurs.",
        ]
        manifest["resources"] = {
            "preflight_initial": manifest["preflight_initial"],
            "jobs": {
                label: {
                    "wall_seconds": job["wall_seconds"],
                    "observed_resources": job["observed_resources"],
                    "yarn_app": job["yarn"].get("app"),
                    "tasks_summary": job["yarn"].get("tasks_summary"),
                }
                for label, job in jobs_report.items()
            },
            "validation_seconds": manifest["validation"].get("duration_seconds"),
            "independent_sample_seconds": manifest.get("independent_sample", {}).get("seconds"),
            "runner_wall_seconds": round(time.perf_counter() - t_global, 3),
        }
        manifest["status"] = "SUCCEEDED"
    except Exception as exc:  # noqa: BLE001
        manifest["status"] = "FAILED"
        errors.append(f"{type(exc).__name__}: {exc}")
    finally:
        manifest["completed_at"] = utc_now()
        manifest["duration_seconds"] = round(time.perf_counter() - t_global, 3)

    # Écriture locale du manifeste (toujours, succès ou échec)
    output_text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if args.manifest_local_out is not None:
        args.manifest_local_out.parent.mkdir(parents=True, exist_ok=True)
        args.manifest_local_out.write_text(output_text, encoding="utf-8")
    # Persistance HDFS du manifeste de run (si HDFS accessible)
    local_tmp: Path | None = None
    try:
        run_dir = f"{args.hdfs_root}/runs/{run_id}"
        client.hdfs_mkdir(run_dir)
        fd, tmp_name = tempfile.mkstemp(prefix="analytics_manifest_", suffix=".json")
        os.close(fd)
        local_tmp = Path(tmp_name)
        local_tmp.write_text(output_text, encoding="utf-8")
        hdfs_manifest_path = f"{run_dir}/analytics_manifest.json"
        if client.exists(hdfs_manifest_path):
            client.hdfs_rm(hdfs_manifest_path)
        client.upload_from_host(local_tmp, hdfs_manifest_path)
        manifest["manifest_persisted"] = {
            "hdfs_path": hdfs_manifest_path,
            "local_path": str(args.manifest_local_out) if args.manifest_local_out else None,
        }
        if args.manifest_local_out is not None:
            args.manifest_local_out.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
    except Exception as exc:  # noqa: BLE001
        manifest["manifest_persisted"] = {"error": f"{type(exc).__name__}: {exc}"}
    finally:
        if local_tmp is not None:
            local_tmp.unlink(missing_ok=True)
    print(json.dumps({
        "status": manifest["status"],
        "run_id": run_id,
        "jobs": {
            k: {
                "success": v.get("success"),
                "wall_seconds": v.get("wall_seconds"),
                "application_id": v.get("application_id"),
                "client_final_state": v.get("client_final_state"),
            }
            for k, v in manifest.get("jobs", {}).items()
        },
        "reconciliation": manifest.get("reconciliation"),
        "independent_sample": manifest.get("independent_sample"),
        "errors": manifest["errors"],
        "manifest_persisted": manifest.get("manifest_persisted"),
    }, ensure_ascii=False))
    return 0 if manifest["status"] == "SUCCEEDED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
