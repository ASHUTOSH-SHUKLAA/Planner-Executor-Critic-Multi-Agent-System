"use client";

import React, { useState, useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ExternalLink, ShoppingCart, Globe, X } from "lucide-react";
import { SourceItem } from "@/lib/research-view-model";
import { getProxiedImageUrl } from "@/lib/api";

interface AnswerBodyProps {
  markdown: string;
  sources?: SourceItem[];
  highlightedDomain?: string | null;
  onHoverDomain?: (domain: string | null) => void;
}

export function AnswerBody({
  markdown,
  sources = [],
  highlightedDomain,
  onHoverDomain,
}: AnswerBodyProps) {
  const [hoveredCitation, setHoveredCitation] = useState<{
    source: SourceItem;
    x: number;
    y: number;
    flipAbove?: boolean;
  } | null>(null);

  const hoverTimerRef = useRef<NodeJS.Timeout | null>(null);
  const closeTimerRef = useRef<NodeJS.Timeout | null>(null);
  const isInsideCardRef = useRef<boolean>(false);

  // Automatically dismiss citation card on scroll, outside pointer down, or escape
  useEffect(() => {
    if (!hoveredCitation) return;

    const dismiss = () => {
      isInsideCardRef.current = false;
      setHoveredCitation(null);
      onHoverDomain?.(null);
    };

    window.addEventListener("scroll", dismiss, { passive: true, capture: true });
    window.addEventListener("blur", dismiss);
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") dismiss();
    };
    window.addEventListener("keydown", handleKey);
    const handlePointerDown = (e: PointerEvent) => {
      const target = e.target as HTMLElement | null;
      if (!target?.closest?.('[data-citation-card="true"]') && !target?.closest?.('[data-citation-link="true"]')) {
        dismiss();
      }
    };
    window.addEventListener("pointerdown", handlePointerDown);

    return () => {
      window.removeEventListener("scroll", dismiss, { capture: true });
      window.removeEventListener("blur", dismiss);
      window.removeEventListener("keydown", handleKey);
      window.removeEventListener("pointerdown", handlePointerDown);
    };
  }, [hoveredCitation, onHoverDomain]);

  // Helper to find source by URL, domain, or id
  const findSource = (urlOrDomainOrId: string): SourceItem | undefined => {
    return sources.find(
      (s) =>
        (s.id && s.id.toLowerCase() === urlOrDomainOrId.toLowerCase()) ||
        s.url.toLowerCase() === urlOrDomainOrId.toLowerCase() ||
        s.domain.toLowerCase() === urlOrDomainOrId.toLowerCase() ||
        (urlOrDomainOrId.includes(s.domain.toLowerCase()) && s.domain.length > 3)
    );
  };

  // Pre-process markdown to resolve [src_xxxx] tokens into interactive markdown links if matching sources exist
  const processedMarkdown = React.useMemo(() => {
    if (!markdown) return "";
    if (!sources || sources.length === 0) return markdown;

    const sourceMap = new Map<string, SourceItem>();
    sources.forEach((s) => {
      if (s.id) sourceMap.set(s.id.toLowerCase(), s);
      if (s.domain) sourceMap.set(s.domain.toLowerCase(), s);
    });

    return markdown.replace(/\[(src_[a-zA-Z0-9_-]+)\](?!\()/g, (match, srcId) => {
      const found = sourceMap.get(srcId.toLowerCase()) || sources.find((s) => s.id?.toLowerCase() === srcId.toLowerCase());
      if (found && found.url) {
        return `[${found.domain || srcId}](${found.url})`;
      }
      return match;
    });
  }, [markdown, sources]);

  return (
    <div
      className="research-answer-body relative text-[var(--text)] font-sans"
      data-testid="research-answer-body"
    >
      <div className="prose dark:prose-invert max-w-none text-[var(--text)]">
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={{
            h1: ({ children }) => (
              <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[var(--text)] mt-8 mb-4 border-b border-[var(--border)] pb-3 font-headline">
                {children}
              </h1>
            ),
            h2: ({ children }) => (
              <h2 className="text-lg sm:text-xl font-bold text-[var(--text)] mt-7 mb-3 tracking-tight flex items-center gap-2 font-headline before:content-[''] before:inline-block before:w-1.5 before:h-5 before:rounded-full before:bg-[var(--accent)]">
                {children}
              </h2>
            ),
            h3: ({ children }) => (
              <h3 className="text-base sm:text-lg font-bold text-[var(--text)] mt-5 mb-2 tracking-tight font-headline">
                {children}
              </h3>
            ),
            p: ({ children }) => (
              <p className="mb-4 leading-[1.7] text-[var(--text)] text-[15.5px] sm:text-[16.5px] w-full">
                {children}
              </p>
            ),
            ul: ({ children }) => (
              <ul className="list-disc pl-5 my-3.5 space-y-2 text-[var(--text)] text-[15.5px] sm:text-[16.5px] w-full">
                {children}
              </ul>
            ),
            ol: ({ children }) => (
              <ol className="list-decimal pl-5 my-3.5 space-y-2 text-[var(--text)] text-[15.5px] sm:text-[16.5px] w-full">
                {children}
              </ol>
            ),
            li: ({ children }) => (
              <li className="leading-[1.7] text-[var(--text)]">{children}</li>
            ),
            table: ({ children }) => (
              <div className="overflow-x-auto my-6 rounded-2xl border border-[var(--border)] shadow-xs bg-[var(--surface)]">
                <table className="min-w-full divide-y divide-[var(--border)] text-xs text-left">
                  {children}
                </table>
              </div>
            ),
            thead: ({ children }) => (
              <thead className="bg-[var(--surface-hover)] text-[var(--text)] font-semibold font-mono text-[11px] uppercase tracking-wider">
                {children}
              </thead>
            ),
            tbody: ({ children }) => (
              <tbody className="divide-y divide-[var(--border)] bg-[var(--surface)]">
                {children}
              </tbody>
            ),
            tr: ({ children }) => (
              <tr className="hover:bg-[var(--surface-hover)]/60 transition-colors">
                {children}
              </tr>
            ),
            th: ({ children }) => (
              <th className="px-4 py-3 font-semibold text-[var(--text)] uppercase tracking-wider text-[11px] font-mono">
                {children}
              </th>
            ),
            td: ({ children }) => (
              <td className="px-4 py-3 text-[var(--text)] whitespace-normal leading-relaxed text-xs">
                {children}
              </td>
            ),
            code: ({ inline, className, children, ...props }: any) => {
              if (inline) {
                return (
                  <code className="px-1.5 py-0.5 rounded-md bg-[var(--surface-hover)] border border-[var(--border)] font-mono text-xs text-[var(--accent)] font-medium">
                    {children}
                  </code>
                );
              }
              return (
                <div className="relative my-4 rounded-xl border border-[var(--border)] bg-[#121929] text-[#f4f1f8] overflow-hidden shadow-xs">
                  <pre className="p-4 overflow-x-auto text-xs font-mono leading-relaxed">
                    <code {...props}>{children}</code>
                  </pre>
                </div>
              );
            },
            blockquote: ({ children }) => (
              <blockquote className="border-l-4 border-[var(--accent)] pl-4 py-2.5 bg-[var(--accent)]/5 rounded-r-xl my-4 text-[var(--text)] not-italic border-y border-r border-[var(--border)]/60">
                {children}
              </blockquote>
            ),
            img: ({ src, alt }) => {
              const originalSrc = typeof src === "string" ? src : "";
              const proxied = getProxiedImageUrl(originalSrc);
              return (
                <span className="block my-4 not-prose">
                  <span className="relative inline-block max-w-full rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-3 shadow-md overflow-hidden transition-transform hover:scale-[1.01]">
                    <img
                      src={proxied}
                      alt={alt || "Illustration"}
                      className="max-h-72 w-auto object-contain mx-auto rounded-xl"
                      loading="lazy"
                      referrerPolicy="no-referrer"
                      onError={(e) => {
                        const target = e.currentTarget;
                        if (originalSrc && target.src !== originalSrc) {
                          target.src = originalSrc;
                        } else {
                          // Hide broken image container cleanly without hardcoded mock imagery
                          target.style.display = "none";
                          const parentCard = target.closest("span.not-prose");
                          if (parentCard) {
                            (parentCard as HTMLElement).style.display = "none";
                          }
                        }
                      }}
                    />
                    {alt && (
                      <span className="block text-center text-[11px] font-semibold text-[var(--text-muted)] mt-2 truncate max-w-xs sm:max-w-md mx-auto">
                        {alt}
                      </span>
                    )}
                  </span>
                </span>
              );
            },
            a: ({ href, children }) => {
              if (!href) return <span>{children}</span>;
              const lower = href.toLowerCase();

              // Safe retail link rendering: show shopping button
              const isEdu =
                lower.includes(".edu") ||
                lower.includes(".ac.in") ||
                lower.includes("nirfindia.org");
              const isRetail =
                (lower.includes("amazon.") ||
                  lower.includes("flipkart.") ||
                  lower.includes("croma.") ||
                  lower.includes("reliancedigital.") ||
                  lower.includes("cardekho.") ||
                  lower.includes("carwale.") ||
                  lower.includes("bestbuy.") ||
                  lower.includes("walmart.")) &&
                !isEdu;

              if (isRetail) {
                return (
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 px-3 py-1 my-0.5 rounded-lg text-xs font-semibold bg-[var(--accent)]/10 text-[var(--accent)] border border-[var(--accent)]/25 hover:bg-[var(--accent)]/20 transition-all shadow-2xs no-underline"
                  >
                    <ShoppingCart className="h-3.5 w-3.5 text-[var(--accent)]" />
                    <span>{children}</span>
                    <ExternalLink className="h-2.5 w-2.5 opacity-60 ml-0.5" />
                  </a>
                );
              }

              // Check if this link corresponds to a grounded source citation
              const matchingSource = findSource(href);
              const isMatchingHighlighted =
                matchingSource &&
                highlightedDomain &&
                matchingSource.domain.toLowerCase() ===
                highlightedDomain.toLowerCase();

              return (
                <span className="relative inline-block">
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    data-citation-link="true"
                    onMouseEnter={(e) => {
                      if (matchingSource) {
                        if (closeTimerRef.current) {
                          clearTimeout(closeTimerRef.current);
                          closeTimerRef.current = null;
                        }
                        const rect = e.currentTarget.getBoundingClientRect();
                        const flipAbove = typeof window !== "undefined" && rect.bottom + 170 > window.innerHeight && rect.top > 180;
                        if (hoverTimerRef.current) clearTimeout(hoverTimerRef.current);
                        hoverTimerRef.current = setTimeout(() => {
                          setHoveredCitation({
                            source: matchingSource,
                            x: rect.left,
                            y: flipAbove ? rect.top : rect.bottom,
                            flipAbove,
                          });
                          onHoverDomain?.(matchingSource.domain);
                        }, 160);
                      }
                    }}
                    onMouseLeave={() => {
                      if (hoverTimerRef.current) {
                        clearTimeout(hoverTimerRef.current);
                        hoverTimerRef.current = null;
                      }
                      closeTimerRef.current = setTimeout(() => {
                        if (!isInsideCardRef.current) {
                          setHoveredCitation(null);
                          onHoverDomain?.(null);
                        }
                      }, 160);
                    }}
                    onClick={() => {
                      if (hoverTimerRef.current) clearTimeout(hoverTimerRef.current);
                      if (closeTimerRef.current) clearTimeout(closeTimerRef.current);
                      isInsideCardRef.current = false;
                      setHoveredCitation(null);
                      onHoverDomain?.(null);
                    }}
                    className={`inline-flex items-center gap-1 font-medium transition-colors cursor-pointer ${matchingSource
                      ? "text-[var(--accent)] hover:underline decoration-1"
                      : "text-[var(--accent)] hover:underline"
                      } ${isMatchingHighlighted ? "ring-2 ring-[var(--accent)] rounded px-0.5 bg-[var(--accent)]/10" : ""}`}
                  >
                    <span>{children}</span>
                    <ExternalLink className="h-2.5 w-2.5 inline opacity-70" />
                  </a>
                </span>
              );
            },
          }}
        >
          {processedMarkdown}
        </ReactMarkdown>
      </div>

      {/* Citation Popover / Hover Card */}
      {hoveredCitation && (
        <div
          data-citation-card="true"
          onMouseEnter={() => {
            isInsideCardRef.current = true;
            if (closeTimerRef.current) {
              clearTimeout(closeTimerRef.current);
              closeTimerRef.current = null;
            }
          }}
          onMouseLeave={() => {
            isInsideCardRef.current = false;
            setHoveredCitation(null);
            onHoverDomain?.(null);
          }}
          className="fixed z-50 w-72 rounded-xl border border-[var(--border)] bg-[var(--surface-elevated)] p-3 shadow-xl animate-in fade-in zoom-in-95 duration-100 select-none text-[var(--text)]"
          style={{
            left: `${Math.min(typeof window !== "undefined" ? window.innerWidth - 300 : 200, Math.max(16, hoveredCitation.x - 20))}px`,
            top: hoveredCitation.flipAbove
              ? `${Math.max(16, hoveredCitation.y - 150)}px`
              : `${Math.min(typeof window !== "undefined" ? window.innerHeight - 150 : 600, hoveredCitation.y + 8)}px`,
          }}
        >
          <div className="flex items-center justify-between gap-2 mb-1.5">
            <div className="flex items-center gap-2 min-w-0">
              {hoveredCitation.source.faviconUrl ? (
                <img
                  src={hoveredCitation.source.faviconUrl}
                  alt=""
                  className="h-3.5 w-3.5 rounded-xs shrink-0 object-contain"
                />
              ) : (
                <Globe className="h-3.5 w-3.5 text-[var(--accent)] shrink-0" />
              )}
              <span className="font-mono text-[11px] font-semibold text-[var(--text-muted)] truncate">
                {hoveredCitation.source.domain}
              </span>
            </div>
            <button
              onClick={() => {
                isInsideCardRef.current = false;
                setHoveredCitation(null);
                onHoverDomain?.(null);
              }}
              className="text-[var(--text-muted)] hover:text-[var(--text)] p-0.5 rounded cursor-pointer"
              title="Dismiss"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
          <p className="text-xs font-semibold text-[var(--text)] line-clamp-2 leading-snug mb-1">
            {hoveredCitation.source.title}
          </p>
          {hoveredCitation.source.snippet && (
            <p className="text-[11px] text-[var(--text-muted)] italic line-clamp-2 mb-2 leading-tight">
              &quot;{hoveredCitation.source.snippet}&quot;
            </p>
          )}
          <a
            href={hoveredCitation.source.url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={() => {
              isInsideCardRef.current = false;
              setHoveredCitation(null);
              onHoverDomain?.(null);
            }}
            className="inline-flex items-center gap-1 text-[11px] font-semibold text-[var(--accent)] hover:underline cursor-pointer"
          >
            <span>View source</span>
            <ExternalLink className="h-2.5 w-2.5" />
          </a>
        </div>
      )}
    </div>
  );
}

