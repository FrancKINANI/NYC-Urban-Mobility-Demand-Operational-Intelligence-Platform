import type { ReactNode } from "react";

export function Notice({
  tone = "info",
  title,
  children,
}: {
  tone?: "info" | "warning" | "danger";
  title?: string;
  children: ReactNode;
}) {
  return (
    <div className={`notice notice--${tone}`} role={tone === "danger" ? "alert" : "note"}>
      {title ? <strong className="notice__title">{title}</strong> : null}
      <div className="notice__body">{children}</div>
    </div>
  );
}
