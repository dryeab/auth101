import * as React from "react";
import { codeToHtml } from "shiki";
import { Copy, Check } from "lucide-react";

import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { useTheme } from "../theme-provider";

/** Languages supported by the highlighter (add more as needed). */
export type CodeBlockLang =
  | "python"
  | "typescript"
  | "ts"
  | "javascript"
  | "js"
  | "json"
  | "bash"
  | "sh"
  | "html"
  | "css"
  | "yaml"
  | "markdown"
  | "md";

const LANG_ALIASES: Record<string, string> = {
  ts: "typescript",
  js: "javascript",
  sh: "bash",
  md: "markdown"
};

const LANG_LABELS: Record<string, string> = {
  python: "Python",
  typescript: "TypeScript",
  javascript: "JavaScript",
  json: "JSON",
  bash: "Bash",
  sh: "Shell",
  html: "HTML",
  css: "CSS",
  yaml: "YAML",
  markdown: "Markdown"
};

export interface CodeBlockProps {
  /** Raw code string to highlight. */
  code: string;
  /** Language for syntax highlighting. */
  language?: CodeBlockLang | string;
  /** Optional filename or title shown in the header. */
  filename?: string;
  /** Show copy button. */
  showCopy?: boolean;
  /** Shiki theme. Use a theme that fits your docs (e.g. one-dark-pro, github-dark, nord). */
  themeDark?:
    | "github-dark"
    | "github-light"
    | "nord"
    | "vitesse-dark"
    | "vitesse-light"
    | "one-dark-pro"
    | "github-dark-default";

  themeLight?: "github-light-default";
  /** Additional class for the wrapper. */
  className?: string;
}

export function CodeBlock({
  code,
  language = "typescript",
  filename,
  showCopy = true,
  themeLight= "github-light-default",
  themeDark = "github-dark-default",
  className
}: CodeBlockProps) {
  const [html, setHtml] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [copied, setCopied] = React.useState(false);
  const containerRef = React.useRef<HTMLDivElement>(null);

  const lang = (LANG_ALIASES[language] ?? language) as CodeBlockLang;
  const label = LANG_LABELS[lang] ?? language;

  const globalTheme = useTheme();
  const theme = globalTheme.theme === "dark" ? themeDark : themeLight;


  React.useEffect(() => {
    let cancelled = false;

    async function highlight() {
      try {
        const out = await codeToHtml(code.trimEnd(), {
          lang: lang === "ts" ? "typescript" : lang,
          theme
        });
        if (!cancelled) setHtml(out);
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "Highlighting failed");
          setHtml(null);
        }
      }
    }

    highlight();
    return () => {
      cancelled = true;
    };
  }, [code, lang, theme]);

  const copyCode = React.useCallback(async () => {
    try {
      await navigator.clipboard.writeText(code.trimEnd());
      setCopied(true);
      const t = setTimeout(() => setCopied(false), 2000);
      return () => clearTimeout(t);
    } catch {
      // ignore
    }
  }, [code]);

  if (error) {
    return (
      <div
        className={cn(
          "rounded-lg border border-destructive/50 bg-destructive/10 p-4 font-mono text-sm text-destructive",
          className
        )}
      >
        <p>{error}</p>
        <pre className="mt-2 overflow-x-auto whitespace-pre text-muted-foreground">
          {code}
        </pre>
      </div>
    );
  }

  return (
    <div
      className={cn(
        "overflow-hidden rounded-lg border border-border text-sm",
        className
      )}
    >
      <div className="flex items-center justify-between gap-2 border-b border-border bg-terminal px-3 py-2">
        <div className="flex min-w-0 items-center gap-2">
          {filename ? (
            <span className="truncate font-medium text-foreground">
              {filename}
            </span>
          ) : (
            <span className="rounded-md bg-terminal px-2 py-0.5 font-mono text-xs text-muted-foreground">
              {label}
            </span>
          )}
        </div>
        {showCopy && (
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            className="shrink-0 text-muted-foreground "
            onClick={copyCode}
            aria-label={copied ? "Copied" : "Copy code"}
          >
            {copied ? (
              <Check className="size-3.5 text-green-600 dark:text-green-400 " />
            ) : (
              <Copy className="size-3.5" />
            )}
          </Button>
        )}
      </div>
      <div className="relative overflow-x-auto">
        <div
          ref={containerRef}
          className={cn(
            "min-w-max [&_pre]:m-0 [&_pre]:overflow-x-auto [&_pre]:p-4 [&_pre]:font-mono [&_pre]:text-[13px] [&_pre]:leading-relaxed"
          )}
          {...(html
            ? { dangerouslySetInnerHTML: { __html: html } }
            : {
                children: (
                  <pre className="m-0 overflow-x-auto p-4 font-mono text-[13px] leading-relaxed text-muted-foreground">
                    <code>{code}</code>
                  </pre>
                )
              })}
        />
      </div>
    </div>
  );
}
