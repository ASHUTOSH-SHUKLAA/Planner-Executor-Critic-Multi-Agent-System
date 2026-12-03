"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BrandMark } from "@/components/brand-mark";
import { ResearchSidebar } from "@/components/research-sidebar";
import { SidebarProvider } from "@/components/ui/sidebar";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/lib/auth-context";
import { useToast } from "@/lib/toast-context";
import { useResearch } from "@/lib/research-context";
import {
  WorkflowListItem,
  apiListWorkflows,
  apiDownloadWorkflow,
} from "@/lib/api";
import {
  FileDown,
  FileText,
  Search,
  CheckCircle2,
  XCircle,
  Clock,
  Sparkles,
  ArrowRight,
  RefreshCw,
  Bookmark,
  X,
  Globe,
  Trash2,
} from "lucide-react";

export default function HistoryPage() {
  const router = useRouter();
  const { token, user, isAuthenticated, isLoading: authLoading } = useAuth();
  const { success, error } = useToast();
  const { isRunning, goal, elapsedSeconds, handleNewResearch } = useResearch();

  const [workflows, setWorkflows] = useState<WorkflowListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  // Saved Reports State
  const [savedReports, setSavedReports] = useState<
    { workflow_id: string; task: string; saved_at: string; sources_count?: number }[]
  >([]);
  const [isSavedReportsModalOpen, setIsSavedReportsModalOpen] = useState(false);

  const userSavedReportsKey = React.useMemo(() => {
    if (user?.id) return `aegisflow_saved_reports_${user.id}`;
    if (user?.email) return `aegisflow_saved_reports_${encodeURIComponent(user.email)}`;
    return "aegisflow_saved_reports_guest";
  }, [user?.id, user?.email]);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(userSavedReportsKey);
      if (raw) {
        setSavedReports(JSON.parse(raw));
      } else {
        const legacy = localStorage.getItem("triad_flow_saved_reports");
        if (legacy) {
          setSavedReports(JSON.parse(legacy));
          localStorage.setItem(userSavedReportsKey, legacy);
        } else {
          setSavedReports([]);
        }
      }
    } catch {
      setSavedReports([]);
    }
  }, [userSavedReportsKey]);

  const removeSavedReport = (wfId: string) => {
    setSavedReports((prev) => {
      const updated = prev.filter((r) => r.workflow_id !== wfId);
      try {
        localStorage.setItem(userSavedReportsKey, JSON.stringify(updated));
      } catch {}
      return updated;
    });
  };

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.replace("/");
    }
  }, [isAuthenticated, authLoading, router]);

  // Handle Back-Forward Cache (bfcache) restoration: if user backs into history while logged out, immediately navigate to landing
  useEffect(() => {
    const handlePageShow = (e: PageTransitionEvent) => {
      if (e.persisted) {
        const token = localStorage.getItem("pec_token");
        if (!token) {
          window.location.replace("/");
        }
      }
    };
    window.addEventListener("pageshow", handlePageShow);
    return () => window.removeEventListener("pageshow", handlePageShow);
  }, []);

  const fetchWorkflows = async () => {
    if (!token) return;
    setLoading(true);
    setFetchError(null);
    try {
      const data = await apiListWorkflows(token);
      setWorkflows(data || []);
    } catch (err: any) {
      const msg = err.message || "Failed to load workflow history";
      setFetchError(msg);
      error(msg, "Error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (token) {
      fetchWorkflows();
    } else {
      setWorkflows([]);
    }
  }, [token]);

  const handleDownload = async (workflowId: string, format: "pdf" = "pdf") => {
    if (!token) return;
    setDownloadingId(`${workflowId}_${format}`);
    try {
      const { blob, filename } = await apiDownloadWorkflow(workflowId, format, token);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;

      const item = (workflows || []).find((w) => w.workflow_id === workflowId);
      const rawTitle = item?.task || "";
      const taskSlug = rawTitle
        .replace(/[^\w\s-]/g, "")
        .trim()
        .toLowerCase()
        .replace(/[-\s]+/g, "-")
        .slice(0, 55);
      const finalFilename =
        (!filename || filename.startsWith("synora_") || filename.startsWith("synora-")) && taskSlug
          ? `${taskSlug}.${format}`
          : (filename || `synora_report.${format}`);

      a.download = finalFilename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      success("Report downloaded as PDF", "Download Complete");
    } catch (err: any) {
      error(err.message || "Download failed", "Download Error");
    } finally {
      setDownloadingId(null);
    }
  };

  const filteredWorkflows = (workflows || []).filter((w) =>
    (w.task || "").toLowerCase().includes(searchTerm.toLowerCase())
  );

  if (authLoading || !isAuthenticated) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-[var(--background)] text-[var(--foreground)]">
        <BrandMark className="h-12 w-12 animate-pulse mb-4" />
        <div className="h-4 w-4 border-2 border-[#6259b5] border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <SidebarProvider
      defaultOpen={false}
      style={{
        "--sidebar-width": "220px",
        "--sidebar-width-icon": "64px",
      } as React.CSSProperties}
    >
      <div className="workspace-shell flex h-screen w-full overflow-hidden bg-[var(--bg)] text-[var(--text)]">
        <ResearchSidebar
          onNewResearch={() => {
            handleNewResearch();
            router.push("/");
          }}
          onSelectWorkflow={(id) => router.push(`/?workflow_id=${id}`)}
          onOpenSavedReports={() => setIsSavedReportsModalOpen(true)}
          savedReportsCount={savedReports.length}
        />
        <div className="flex-1 flex flex-col min-w-0 h-screen max-h-screen overflow-y-auto">
          <main className="history-screen flex-1 w-full max-w-[1680px] mx-auto px-6 sm:px-10 lg:px-12 pt-12 sm:pt-16 pb-16 flex flex-col gap-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#dce2ee] dark:border-[#303b58] pb-5">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#1b2235] dark:text-[#ffffff]">
              Research Workflow History
            </h1>
          </div>

          <div className="flex items-center gap-2">
            <ThemeToggle />
          </div>
        </div>

        {/* Active Research Banner (if running in background) */}
        {isRunning && (
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-2xl border border-[#6259b5]/30 bg-[#efedff]/80 dark:bg-[#8980d8]/15 backdrop-blur-md shadow-sm">
            <div className="flex items-center gap-3">
              <div className="relative flex h-3 w-3 shrink-0">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#6259b5] opacity-75"></span>
                <span className="relative inline-flex rounded-full h-3 w-3 bg-[#6259b5]"></span>
              </div>
              <div className="min-w-0">
                <div className="text-xs font-semibold text-[#1b2235] dark:text-[#ffffff] flex items-center gap-2">
                  <span>Deep Research in progress</span>
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#6259b5]/10 dark:bg-[#8980d8]/30 text-[#6259b5] dark:text-[#c6c2fa]">
                    {elapsedSeconds}s elapsed
                  </span>
                </div>
                <p className="text-[11px] text-[#626b82] dark:text-[#a9b2c6] line-clamp-1 mt-0.5">
                  {goal || "Autonomous research loop running"}
                </p>
              </div>
            </div>
            <Link
              href="/"
              className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#6259b5] hover:bg-[#51489d] text-white text-xs font-semibold shadow-xs transition-colors shrink-0"
            >
              <span>Return to Live Workspace</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        )}

        {/* Search bar */}
        <div className="relative max-w-md">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-[#626b82]" />
          <Input
            type="text"
            placeholder="Filter research tasks..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full rounded-xl border border-[#dce2ee] dark:border-[#303b58] bg-[#ffffff] dark:bg-[#1b2438] py-2.5 pl-10 pr-4 text-xs text-[#1b2235] dark:text-[#ffffff] placeholder-[#626b82] focus:border-[#6259b5] focus:outline-none focus:ring-1 focus:ring-[#6259b5] transition-colors"
          />
        </div>

        {/* Content Table / List */}
        {loading ? (
          <div className="rounded-2xl border border-[#dce2ee] dark:border-[#303b58] bg-[#ffffff] dark:bg-[#0c1120] overflow-hidden shadow-xs animate-pulse">
            <div className="h-11 bg-[#eef1f8]/60 dark:bg-[#1b2438]/60 border-b border-[#dce2ee] dark:border-[#303b58]" />
            <div className="divide-y divide-[#dce2ee]/60 dark:divide-[#303b58]/60">
              {[1, 2, 3, 4, 5].map((i) => (
                <div key={i} className="p-4 sm:px-6 flex items-center justify-between gap-4">
                  <div className="space-y-2 flex-1 max-w-md">
                    <div className="h-3.5 bg-[#e2e8f0] dark:bg-[#1e293b] rounded w-3/4" />
                    <div className="h-2.5 bg-[#e2e8f0]/60 dark:bg-[#1e293b]/60 rounded w-1/4" />
                  </div>
                  <div className="h-5 w-20 bg-[#e2e8f0] dark:bg-[#1e293b] rounded-full shrink-0" />
                  <div className="h-3.5 w-16 bg-[#e2e8f0] dark:bg-[#1e293b] rounded shrink-0 hidden sm:block" />
                  <div className="h-3.5 w-16 bg-[#e2e8f0] dark:bg-[#1e293b] rounded shrink-0 hidden sm:block" />
                  <div className="h-3.5 w-24 bg-[#e2e8f0] dark:bg-[#1e293b] rounded shrink-0 hidden sm:block" />
                  <div className="h-8 w-24 bg-[#e2e8f0] dark:bg-[#1e293b] rounded-xl shrink-0" />
                </div>
              ))}
            </div>
          </div>
        ) : fetchError ? (
          <div className="rounded-2xl border border-rose-500/30 bg-[#ffffff] dark:bg-[#1b2438] p-10 text-center">
            <div className="mx-auto h-12 w-12 rounded-xl bg-rose-500/10 flex items-center justify-center text-rose-500 mb-4">
              <XCircle className="h-6 w-6" />
            </div>
            <h3 className="text-base font-semibold text-[#1b2235] dark:text-[#ffffff] mb-1">
              Unable to load workflow history
            </h3>
            <p className="text-xs text-[#626b82] dark:text-[#a9b2c6] max-w-md mx-auto mb-5">
              {fetchError}
            </p>
            <button
              type="button"
              onClick={fetchWorkflows}
              className="inline-flex items-center gap-2 rounded-xl bg-[#6259b5] px-5 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-[#51489d] transition-colors cursor-pointer"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Retry</span>
            </button>
          </div>
        ) : filteredWorkflows.length === 0 ? (
          <div className="rounded-2xl border border-[#dce2ee] dark:border-[#303b58] bg-[#ffffff] dark:bg-[#1b2438] p-12 text-center">
            <div className="mx-auto h-12 w-12 rounded-xl bg-[#eef1f8] dark:bg-[#1b2235] flex items-center justify-center text-[#626b82] mb-4">
              <FileText className="h-6 w-6" />
            </div>
            <h3 className="text-base font-semibold text-[#1b2235] dark:text-[#ffffff] mb-1">
              {searchTerm ? "No matching workflows found" : "No research workflows yet"}
            </h3>
            <p className="text-xs text-[#626b82] dark:text-[#a9b2c6] max-w-sm mx-auto mb-6">
              {searchTerm
                ? "Try searching with different keywords."
                : "Execute a research task in the workspace to see it recorded here with full token telemetry and exportable reports."}
            </p>
            {!searchTerm && (
              <button
                type="button"
                onClick={() => {
                  handleNewResearch();
                  router.push("/");
                }}
                className="inline-flex items-center gap-2 rounded-xl bg-[#6259b5] px-5 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-[#51489d] transition-colors cursor-pointer"
              >
                <span>Launch Workspace</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        ) : (
          <div className="rounded-2xl border border-[#dce2ee] dark:border-[#303b58] bg-[#ffffff] dark:bg-[#0c1120] overflow-hidden shadow-xs">
            {/* Mobile Cards List (< sm screens) */}
            <div className="sm:hidden divide-y divide-[#dce2ee] dark:divide-[#303b58]">
              {filteredWorkflows.map((wf) => (
                <div
                  key={wf.workflow_id}
                  onClick={() => router.push(`/?workflow_id=${wf.workflow_id}`)}
                  className="p-4 hover:bg-[#f4f6fb] dark:hover:bg-[#1b2438] transition-colors cursor-pointer space-y-2.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex-1 min-w-0">
                      <h4 className="text-xs font-semibold text-[#1b2235] dark:text-[#ffffff] line-clamp-2 leading-snug">
                        {wf.task || "Untitled Research"}
                      </h4>
                      <p className="text-[10px] text-[#626b82] font-mono mt-0.5">
                        ID: {wf.workflow_id}
                      </p>
                    </div>
                    <span
                      className={`shrink-0 inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        wf.status === "COMPLETED"
                          ? "bg-[#efedff] dark:bg-[#8980d8]/20 text-[#6259b5] dark:text-[#c6c2fa] border border-[#6259b5]/30"
                          : wf.status === "FAILED"
                          ? "bg-[#D62832]/10 text-[#D62832] border border-[#D62832]/30"
                          : "bg-[#12b9d5]/15 text-[#12b9d5] border border-[#12b9d5]/30"
                      }`}
                    >
                      {wf.status === "COMPLETED" ? (
                        <CheckCircle2 className="h-3 w-3" />
                      ) : wf.status === "FAILED" ? (
                        <XCircle className="h-3 w-3" />
                      ) : (
                        <Clock className="h-3 w-3 animate-spin" />
                      )}
                      <span>{wf.status}</span>
                    </span>
                  </div>

                  <div className="flex items-center justify-between text-[11px] text-[#626b82] dark:text-[#a9b2c6] pt-1">
                    <div className="flex items-center gap-2 font-mono text-[10px]">
                      <span>{(wf.total_tokens ?? 0).toLocaleString()} tok</span>
                      <span>•</span>
                      <span>${(wf.estimated_cost_usd ?? 0).toFixed(4)}</span>
                    </div>

                    <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => handleDownload(wf.workflow_id, "pdf")}
                        disabled={downloadingId === `${wf.workflow_id}_pdf`}
                        className="inline-flex items-center justify-center gap-1 min-w-[56px] px-2.5 py-1 rounded-lg border border-[#dce2ee] dark:border-[#303b58] bg-[#ffffff] dark:bg-[#1b2438] text-[10px] font-semibold text-rose-500 cursor-pointer disabled:opacity-50 shrink-0"
                      >
                        {downloadingId === `${wf.workflow_id}_pdf` ? (
                          <>
                            <RefreshCw className="h-3 w-3 animate-spin text-rose-500" />
                            <span>.PDF</span>
                          </>
                        ) : (
                          <>
                            <FileDown className="h-3 w-3 text-rose-500" />
                            <span>.PDF</span>
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Desktop / Tablet Table (Hidden on < sm screens) */}
            <div className="hidden sm:block overflow-x-auto w-full">
              <table className="w-full text-left text-xs text-[#1b2235] dark:text-[#ffffff] border-collapse table-fixed min-w-[760px]">
                <thead className="bg-[#eef1f8] dark:bg-[#1b2438] border-b border-[#dce2ee] dark:border-[#303b58] text-[11px] font-bold uppercase tracking-wider text-[#626b82] dark:text-[#a9b2c6]">
                  <tr>
                    <th scope="col" className="py-3.5 px-4 sm:px-6 w-[40%]">Objective</th>
                    <th scope="col" className="py-3.5 px-3 w-[12%]">Status</th>
                    <th scope="col" className="py-3.5 px-3 w-[9%]">Tokens</th>
                    <th scope="col" className="py-3.5 px-3 w-[9%]">Cost (USD)</th>
                    <th scope="col" className="py-3.5 px-4 w-[18%]">Created At</th>
                    <th scope="col" className="py-3.5 px-4 sm:px-6 text-right w-[12%]">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#dce2ee] dark:divide-[#303b58]">
                  {filteredWorkflows.map((wf) => (
                    <tr
                      key={wf.workflow_id}
                      onClick={() => router.push(`/?workflow_id=${wf.workflow_id}`)}
                      className="hover:bg-[#f4f6fb] dark:hover:bg-[#1b2438] transition-colors cursor-pointer group"
                    >
                      <td className="py-4 px-4 sm:px-6 font-medium text-[#1b2235] dark:text-[#ffffff] align-middle">
                        <div className="line-clamp-2 leading-snug break-words group-hover:text-[#6259b5] dark:group-hover:text-[#c6c2fa] transition-colors">{wf.task}</div>
                        <div className="text-[10px] text-[#626b82] font-mono mt-0.5">
                          ID: {wf.workflow_id}
                        </div>
                      </td>
                      <td className="py-4 px-3 whitespace-nowrap">
                        {wf.status === "COMPLETED" ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-[#efedff] dark:bg-[#8980d8]/20 text-[#6259b5] dark:text-[#c6c2fa] border border-[#6259b5]/30 px-2 py-0.5 text-[10px] font-semibold">
                            <CheckCircle2 className="h-3 w-3" />
                            <span>COMPLETED</span>
                          </span>
                        ) : wf.status === "FAILED" ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-[#D62832]/10 text-[#D62832] border border-[#D62832]/30 px-2 py-0.5 text-[10px] font-semibold">
                            <XCircle className="h-3 w-3" />
                            <span>FAILED</span>
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-full bg-[#12b9d5]/15 text-[#12b9d5] border border-[#12b9d5]/30 px-2 py-0.5 text-[10px] font-semibold">
                            <Clock className="h-3 w-3 animate-spin" />
                            <span>{wf.status}</span>
                          </span>
                        )}
                      </td>
                      <td className="py-4 px-3 whitespace-nowrap font-mono text-[#1b2235] dark:text-[#ffffff]">
                        {(wf.total_tokens ?? 0).toLocaleString()}
                      </td>
                      <td className="py-4 px-3 whitespace-nowrap font-mono text-[#1b2235] dark:text-[#ffffff]">
                        ${(wf.estimated_cost_usd ?? 0).toFixed(5)}
                      </td>
                      <td className="py-4 px-4 whitespace-nowrap text-[#626b82] dark:text-[#a9b2c6] font-mono text-[11px]">
                        {wf.created_at}
                      </td>
                      <td className="py-4 px-4 sm:px-6 whitespace-nowrap text-right">
                        <div className="flex items-center justify-end" onClick={(e) => e.stopPropagation()}>
                          <button
                            onClick={() => handleDownload(wf.workflow_id, "pdf")}
                            disabled={downloadingId === `${wf.workflow_id}_pdf`}
                            title="Download Publication-Ready PDF Report"
                            className="inline-flex items-center justify-center gap-1.5 w-[76px] h-8 rounded-lg border border-[#dce2ee] dark:border-[#303b58] bg-[#ffffff] dark:bg-[#1b2438] text-[11px] font-semibold text-[#1b2235] dark:text-[#ffffff] hover:bg-[#eef1f8] dark:hover:bg-[#1b2235] transition-colors shadow-xs cursor-pointer disabled:opacity-50 shrink-0"
                          >
                            {downloadingId === `${wf.workflow_id}_pdf` ? (
                              <>
                                <RefreshCw className="h-3.5 w-3.5 animate-spin text-rose-500" />
                                <span>.PDF</span>
                              </>
                            ) : (
                              <>
                                <FileDown className="h-3.5 w-3.5 text-rose-500" />
                                <span>.PDF</span>
                              </>
                            )}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>
      </div>
    </div>

    {/* Saved Reports Modal Dialog */}
    {isSavedReportsModalOpen && (
      <div
        className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 dark:bg-black/75 backdrop-blur-xs animate-in fade-in duration-150"
        onClick={() => setIsSavedReportsModalOpen(false)}
      >
        <div
          className="saved-reports-dialog w-full max-w-lg rounded-3xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#131b2e] shadow-2xl p-6 space-y-4 max-h-[85vh] flex flex-col animate-in fade-in zoom-in-95 duration-200"
          onClick={(e) => e.stopPropagation()}
        >
          <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
            <div className="flex items-center gap-2">
              <Bookmark className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Saved Reports
              </h3>
              <span className="px-2 py-0.5 text-[10px] font-mono font-bold rounded-full bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300">
                {savedReports.length}
              </span>
            </div>
            <button
              type="button"
              onClick={() => setIsSavedReportsModalOpen(false)}
              className="p-1.5 rounded-xl text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors cursor-pointer"
              title="Close"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto space-y-2 pr-1 scrollbar-thin">
            {savedReports.length === 0 ? (
              <div className="py-12 text-center space-y-3">
                <div className="w-12 h-12 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 flex items-center justify-center mx-auto text-emerald-600 dark:text-emerald-400">
                  <Bookmark className="h-6 w-6" />
                </div>
                <p className="text-xs font-semibold text-slate-900 dark:text-white">
                  No saved reports yet
                </p>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 max-w-xs mx-auto">
                  When you run a research query, use the Save report action in the workspace to keep it here for quick access.
                </p>
              </div>
            ) : (
              savedReports.map((report) => (
                <div
                  key={report.workflow_id}
                  className="p-3.5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40 hover:bg-white dark:hover:bg-slate-800 hover:border-emerald-400 dark:hover:border-emerald-500/50 hover:shadow-xs transition-all flex items-start justify-between gap-3 group"
                >
                  <div
                    onClick={() => {
                      router.push(`/?workflow_id=${report.workflow_id}`);
                      setIsSavedReportsModalOpen(false);
                    }}
                    className="flex-1 min-w-0 cursor-pointer"
                  >
                    <h4 className="text-xs font-semibold text-slate-900 dark:text-white group-hover:text-emerald-600 dark:group-hover:text-emerald-400 transition-colors truncate">
                      {report.task}
                    </h4>
                    <div className="mt-1 flex items-center gap-2 text-[10px] text-slate-400 dark:text-slate-500">
                      <Clock className="h-3 w-3" />
                      <span>{new Date(report.saved_at).toLocaleDateString()}</span>
                      {typeof report.sources_count === "number" && report.sources_count > 0 && (
                        <>
                          <span>•</span>
                          <Globe className="h-3 w-3" />
                          <span>{report.sources_count} sources</span>
                        </>
                      )}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      removeSavedReport(report.workflow_id);
                    }}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-950/40 transition-colors cursor-pointer shrink-0"
                    title="Remove from saved"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    )}
  </SidebarProvider>
  );
}
