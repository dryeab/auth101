import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export interface DocsTableColumn {
  header: string;
  key: string;
  className?: string;
}

export interface DocsTableProps {
  columns: DocsTableColumn[];
  rows: Record<string, ReactNode>[];
  className?: string;
}

export function DocsTable({ columns, rows, className }: DocsTableProps) {
  return (
    <div
      className={cn(
        "my-4 overflow-x-auto rounded-lg border border-border",
        className
      )}
    >
      <table className="w-full min-w-[32rem] border-collapse text-sm">
        <thead>
          <tr className="border-b border-border bg-muted/50">
            {columns.map((col) => (
              <th
                key={col.key}
                className={cn(
                  "px-4 py-2.5 text-left font-medium text-foreground",
                  col.className
                )}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr
              key={i}
              className="border-b border-border last:border-b-0 even:bg-muted/20"
            >
              {columns.map((col) => (
                <td
                  key={col.key}
                  className={cn(
                    "px-4 py-2.5 align-top text-muted-foreground",
                    col.className
                  )}
                >
                  {row[col.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
