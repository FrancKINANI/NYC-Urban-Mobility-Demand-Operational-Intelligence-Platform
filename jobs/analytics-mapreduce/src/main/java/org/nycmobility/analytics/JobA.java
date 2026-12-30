package org.nycmobility.analytics;

import java.io.IOException;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;
import org.apache.hadoop.mapreduce.lib.output.TextOutputFormat;
import org.apache.hadoop.util.ToolRunner;
import org.apache.parquet.example.data.Group;
import org.apache.parquet.example.data.simple.SimpleGroup;
import org.apache.parquet.hadoop.ParquetInputFormat;
import org.apache.parquet.hadoop.api.ReadSupport;
import org.apache.parquet.hadoop.example.GroupReadSupport;
import org.apache.parquet.schema.GroupType;
import org.apache.parquet.schema.PrimitiveType.PrimitiveTypeName;
import org.apache.parquet.schema.Type;

/**
 * Job A — Demande observée + Performance, grain (hour_start, pickup_location_id).
 *
 * Lit directement les Parquet de clean/ via ParquetInputFormat/GroupReadSupport
 * (D-13), sans conversion texte. Le mapper émet des compteurs/sommes additifs
 * (jamais de moyenne ni de médiane) ; le reducer somme puis calcule les moyennes
 * (sum/count) et écrit deux documents JSONL par clé : demand_hourly_zone et
 * performance_hourly_zone (MultipleOutputs). median_duration_min = null (D-07).
 */
public class JobA implements Tool {
    private Configuration conf;

    @Override
    public void setConf(Configuration conf) { this.conf = conf; }

    @Override
    public Configuration getConf() { return conf; }

    static final String GROUP = "NYC_MOBILITY";
    static final String CFG_RUN_ID = "nyc.run.id";
    static final String CFG_DATASET_VERSION = "nyc.dataset.version";
    // Noms Hadoop sans "_" (MultipleOutputs l'interdit) ; les répertoires de sortie
    // portent les noms de collections : demand_hourly_zone/ et performance_hourly_zone/.
    static final String OUT_DEMAND = "demand";
    static final String OUT_PERFORMANCE = "performance";
    static final String DEMAND_BASE = "demand_hourly_zone/part";
    static final String PERFORMANCE_BASE = "performance_hourly_zone/part";
    static final String PROJ_INVALID = "INVALID_ROWS_IN_CLEAN";
    static final String PROJ_MALFORMED = "MALFORMED_ROWS";

    // Projection Parquet propre au Job A (7 colonnes utiles sur 33) : D-13.
    static final String PROJECTION =
            "message clean_job_a_projection {\n"
            + "  optional int64 pickup_datetime;\n"
            + "  optional int32 pickup_location_id;\n"
            + "  optional double duration_minutes;\n"
            + "  optional double trip_distance_mi;\n"
            + "  optional double estimated_speed_mph;\n"
            + "  required group quality_flags (LIST) {\n"
            + "    repeated group list {\n"
            + "      optional binary element (STRING);\n"
            + "    }\n"
            + "  }\n"
            + "  required boolean is_valid;\n"
            + "}";

    public static class StatsMapper extends Mapper<Void, Group, HourZoneKey, AdditiveStats> {
        private int pickupIdx = -1;
        private int pickupLocationIdx = -1;
        private int durationIdx = -1;
        private int distanceIdx = -1;
        private int speedIdx = -1;
        private int flagsIdx = -1;
        private int validIdx = -1;
        private boolean resolved;
        private final HourZoneKey outKey = new HourZoneKey();
        private final AdditiveStats outStats = new AdditiveStats();

        private void resolveIndexes(GroupType schema) throws IOException {
            try {
                pickupIdx = schema.getFieldIndex("pickup_datetime");
                pickupLocationIdx = schema.getFieldIndex("pickup_location_id");
                durationIdx = schema.getFieldIndex("duration_minutes");
                distanceIdx = schema.getFieldIndex("trip_distance_mi");
                speedIdx = schema.getFieldIndex("estimated_speed_mph");
                flagsIdx = schema.getFieldIndex("quality_flags");
                validIdx = schema.getFieldIndex("is_valid");
                checkPrimitive(schema, pickupIdx, "pickup_datetime", PrimitiveTypeName.INT64);
                checkPrimitive(schema, pickupLocationIdx, "pickup_location_id", PrimitiveTypeName.INT32);
                checkPrimitive(schema, durationIdx, "duration_minutes", PrimitiveTypeName.DOUBLE);
                checkPrimitive(schema, distanceIdx, "trip_distance_mi", PrimitiveTypeName.DOUBLE);
                checkPrimitive(schema, speedIdx, "estimated_speed_mph", PrimitiveTypeName.DOUBLE);
                checkPrimitive(schema, validIdx, "is_valid", PrimitiveTypeName.BOOLEAN);
                Type flagsType = schema.getType(flagsIdx);
                if (flagsType.isPrimitive()) {
                    throw new IOException("quality_flags doit être une liste Parquet");
                }
                resolved = true;
            } catch (RuntimeException exc) {
                throw new IOException("Schéma clean/ incompatible pour Job A : " + exc.getMessage(), exc);
            }
        }

        private static void checkPrimitive(GroupType schema, int idx, String name, PrimitiveTypeName expected)
                throws IOException {
            if (!schema.getType(idx).isPrimitive()) {
                throw new IOException("Champ " + name + " non primitif");
            }
            PrimitiveTypeName actual = schema.getType(idx).asPrimitiveType().getPrimitiveTypeName();
            if (actual != expected) {
                throw new IOException("Type Parquet inattendu pour " + name + " : " + actual + " != " + expected);
            }
        }

        private void malformed(Context context, String message) throws IOException {
            context.getCounter(GROUP, PROJ_MALFORMED).increment(1);
            throw new IOException("Ligne clean/ non conforme (Job A) : " + message);
        }

        @Override
        protected void map(Void ignored, Group row, Context context)
                throws IOException, InterruptedException {
            if (!resolved) {
                if (!(row instanceof SimpleGroup)) {
                    throw new IOException("Groupe Parquet inattendu : " + row.getClass().getName());
                }
                resolveIndexes(((SimpleGroup) row).getType());
            }
            context.getCounter(GROUP, "ROWS_READ").increment(1);

            if (row.getFieldRepetitionCount(validIdx) == 0 || !row.getBoolean(validIdx, 0)) {
                context.getCounter(GROUP, PROJ_INVALID).increment(1);
                throw new IOException("Ligne invalide rencontrée dans clean/ (is_valid=false)");
            }
            if (row.getFieldRepetitionCount(pickupIdx) == 0) {
                malformed(context, "pickup_datetime NULL");
            }
            if (row.getFieldRepetitionCount(pickupLocationIdx) == 0) {
                malformed(context, "pickup_location_id NULL");
            }
            if (row.getFieldRepetitionCount(durationIdx) == 0) {
                malformed(context, "duration_minutes NULL");
            }
            if (row.getFieldRepetitionCount(distanceIdx) == 0) {
                malformed(context, "trip_distance_mi NULL");
            }

            long pickupMicros = row.getLong(pickupIdx, 0);
            int pickupLocationId = row.getInteger(pickupLocationIdx, 0);
            double durationMin = row.getDouble(durationIdx, 0);
            double distanceMi = row.getDouble(distanceIdx, 0);

            if (pickupLocationId < 1 || pickupLocationId > 265) {
                malformed(context, "pickup_location_id hors 1..265 : " + pickupLocationId);
            }
            if (!(durationMin >= 0.0) || !Double.isFinite(durationMin)) {
                malformed(context, "duration_minutes invalide : " + durationMin);
            }
            if (!(distanceMi >= 0.0) || !Double.isFinite(distanceMi)) {
                malformed(context, "trip_distance_mi invalide : " + distanceMi);
            }

            boolean speedValid = false;
            double speed = 0.0;
            if (row.getFieldRepetitionCount(speedIdx) > 0) {
                speed = row.getDouble(speedIdx, 0);
                if (!Double.isFinite(speed) || speed < 0.0) {
                    malformed(context, "estimated_speed_mph invalide : " + speed);
                }
                speedValid = durationMin > 0.0 && distanceMi > 0.0;
            }

            boolean flagged = false;
            if (row.getFieldRepetitionCount(flagsIdx) > 0) {
                Group flagsGroup = row.getGroup(flagsIdx, 0);
                int listCount = flagsGroup.getFieldRepetitionCount("list");
                for (int i = 0; i < listCount; i++) {
                    Group item = flagsGroup.getGroup("list", i);
                    if (item.getFieldRepetitionCount("element") > 0) {
                        flagged = true;
                        break;
                    }
                }
            }

            outKey.set(JsonUtil.floorToHourMicros(pickupMicros), pickupLocationId);
            outStats.set(
                    1L,
                    durationMin,
                    distanceMi,
                    speedValid ? 1L : 0L,
                    speedValid ? speed : 0.0,
                    flagged ? 1L : 0L);
            context.write(outKey, outStats);
            context.getCounter(GROUP, "ROWS_EMITTED").increment(1);
            if (speedValid) {
                context.getCounter(GROUP, "SPEED_VALID_ROWS").increment(1);
            }
            if (flagged) {
                context.getCounter(GROUP, "FLAGGED_ROWS").increment(1);
            }
        }
    }

    public static class StatsCombiner
            extends Reducer<HourZoneKey, AdditiveStats, HourZoneKey, AdditiveStats> {
        @Override
        protected void reduce(HourZoneKey key, Iterable<AdditiveStats> values, Context context)
                throws IOException, InterruptedException {
            AdditiveStats total = new AdditiveStats();
            for (AdditiveStats value : values) {
                total.add(value);
            }
            context.write(key, total);
        }
    }

    public static class StatsReducer
            extends Reducer<HourZoneKey, AdditiveStats, NullWritable, Text> {
        private MultipleOutputs<NullWritable, Text> outputs;
        private String runId;
        private String datasetVersion;

        @Override
        protected void setup(Context context) {
            outputs = new MultipleOutputs<>(context);
            Configuration conf = context.getConfiguration();
            runId = conf.get(CFG_RUN_ID);
            datasetVersion = conf.get(CFG_DATASET_VERSION);
            if (runId == null || runId.isEmpty() || datasetVersion == null || datasetVersion.isEmpty()) {
                throw new IllegalStateException("nyc.run.id et nyc.dataset.version sont obligatoires");
            }
        }

        @Override
        protected void reduce(HourZoneKey key, Iterable<AdditiveStats> values, Context context)
                throws IOException, InterruptedException {
            AdditiveStats total = new AdditiveStats();
            for (AdditiveStats value : values) {
                total.add(value);
            }
            long tripCount = total.getTripCount();
            if (tripCount <= 0) {
                return;
            }
            outputs.write(OUT_DEMAND, NullWritable.get(),
                    new Text(demandJson(runId, datasetVersion, key, total)), DEMAND_BASE);
            outputs.write(OUT_PERFORMANCE, NullWritable.get(),
                    new Text(performanceJson(runId, datasetVersion, key, total)), PERFORMANCE_BASE);
            context.getCounter(GROUP, "KEYS_REDUCED").increment(1);
        }

        static String demandJson(String runId, String datasetVersion, HourZoneKey key, AdditiveStats total) {
            return "{" + commonJson(runId, datasetVersion, key)
                    + ",\"pickup_count\":" + total.getTripCount() + "}";
        }

        static String performanceJson(String runId, String datasetVersion, HourZoneKey key, AdditiveStats total) {
            long tripCount = total.getTripCount();
            double meanDuration = total.getSumDurationMin() / (double) tripCount;
            double meanDistance = total.getSumDistanceMi() / (double) tripCount;
            long speedValidCount = total.getSpeedValidCount();
            String meanSpeed = speedValidCount > 0
                    ? JsonUtil.fixed6(total.getSumSpeedMph() / (double) speedValidCount)
                    : "null";
            return "{" + commonJson(runId, datasetVersion, key)
                    + ",\"trip_count\":" + tripCount
                    + ",\"sum_duration_min\":" + JsonUtil.fixed6(total.getSumDurationMin())
                    + ",\"mean_duration_min\":" + JsonUtil.fixed6(meanDuration)
                    + ",\"median_duration_min\":null"
                    + ",\"sum_distance_mi\":" + JsonUtil.fixed6(total.getSumDistanceMi())
                    + ",\"mean_distance_mi\":" + JsonUtil.fixed6(meanDistance)
                    + ",\"speed_valid_count\":" + speedValidCount
                    + ",\"sum_speed_mph\":" + JsonUtil.fixed6(total.getSumSpeedMph())
                    + ",\"mean_speed_mph\":" + meanSpeed
                    + ",\"flagged_count\":" + total.getFlaggedCount()
                    + "}";
        }

        private static String commonJson(String runId, String datasetVersion, HourZoneKey key) {
            String hourStart = JsonUtil.isoFromNaiveMicros(key.getHourStartMicros());
            return "\"dataset_version\":" + JsonUtil.quote(datasetVersion)
                    + ",\"run_id\":" + JsonUtil.quote(runId)
                    + ",\"hour_start\":" + JsonUtil.quote(hourStart)
                    + ",\"timezone\":" + JsonUtil.quote(JsonUtil.TIMEZONE)
                    + ",\"pickup_location_id\":" + key.getPickupLocationId();
        }

        @Override
        protected void cleanup(Context context) throws IOException, InterruptedException {
            if (outputs != null) {
                outputs.close();
            }
        }
    }

    @Override
    public int run(String[] args) throws Exception {
        if (args.length != 4) {
            System.err.println("Usage: JobA <clean-input-dir> <output-dir> <run-id> <dataset-version>");
            return 2;
        }
        Configuration conf = getConf();
        conf.set(ReadSupport.PARQUET_READ_SCHEMA, PROJECTION);
        conf.set(CFG_RUN_ID, args[2]);
        conf.set(CFG_DATASET_VERSION, args[3]);
        Job job = Job.getInstance(conf, "nyc-mobility-job-a-demand-performance");
        job.setJarByClass(JobA.class);

        job.setInputFormatClass(ParquetInputFormat.class);
        ParquetInputFormat.setReadSupportClass(job, GroupReadSupport.class);
        FileInputFormat.addInputPath(job, new Path(args[0]));
        FileInputFormat.setInputDirRecursive(job, true);

        job.setMapperClass(StatsMapper.class);
        job.setCombinerClass(StatsCombiner.class);
        job.setReducerClass(StatsReducer.class);
        job.setMapOutputKeyClass(HourZoneKey.class);
        job.setMapOutputValueClass(AdditiveStats.class);
        job.setOutputKeyClass(NullWritable.class);
        job.setOutputValueClass(Text.class);
        job.setOutputFormatClass(TextOutputFormat.class);
        MultipleOutputs.addNamedOutput(job, OUT_DEMAND, TextOutputFormat.class,
                NullWritable.class, Text.class);
        MultipleOutputs.addNamedOutput(job, OUT_PERFORMANCE, TextOutputFormat.class,
                NullWritable.class, Text.class);
        FileOutputFormat.setOutputPath(job, new Path(args[1]));

        return job.waitForCompletion(true) ? 0 : 1;
    }

    public static void main(String[] args) throws Exception {
        System.exit(ToolRunner.run(new Configuration(), new JobA(), args));
    }
}
