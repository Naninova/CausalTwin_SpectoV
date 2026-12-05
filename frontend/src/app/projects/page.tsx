"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Archive,
  CheckCircle2,
  Edit3,
  FolderKanban,
  Plus,
  RotateCcw,
  Search,
} from "lucide-react";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useToast } from "@/hooks/useToast";
import { useActiveProject } from "@/hooks/useActiveProject";
import type { Dataset, Project } from "@/types/api";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Input, Select, Textarea } from "@/components/ui/FormControls";
import { Modal } from "@/components/ui/Modal";
import { DataTable } from "@/components/ui/Table";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";

export default function ProjectsPage() {
  const router = useRouter();
  const { pushToast } = useToast();
  const { activeProjectId, setActiveProjectId, refreshProjects } = useActiveProject();

  const [projects, setProjects] = useState<Project[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "active" | "archived">("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Project | null>(null);
  const [name, setName] = useState("");
  const [equipmentName, setEquipmentName] = useState("");
  const [description, setDescription] = useState("");
  const [datasetId, setDatasetId] = useState("");
  const [saving, setSaving] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [projList, dsList] = await Promise.all([
        api.listProjects({ status: statusFilter, search: search.trim() || undefined }),
        api.listDatasets(),
      ]);
      setProjects(projList);
      setDatasets(dsList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load projects.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCreateModal = () => {
    setEditing(null);
    setName("");
    setEquipmentName("");
    setDescription("");
    setDatasetId(datasets[0]?.id || "");
    setModalOpen(true);
  };

  const openEditModal = (project: Project) => {
    setEditing(project);
    setName(project.name);
    setEquipmentName(project.equipment_name);
    setDescription(project.description);
    setDatasetId(project.dataset_id || "");
    setModalOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (name.trim().length < 2) {
      pushToast({
        title: "Invalid project name",
        description: "Project name must be at least 2 characters.",
        variant: "warning",
      });
      return;
    }

    setSaving(true);
    try {
      if (editing) {
        const updated = await api.updateProject(editing.id, {
          name: name.trim(),
          equipment_name: equipmentName.trim(),
          description: description.trim(),
          dataset_id: datasetId || null,
          clear_dataset: !datasetId,
        });
        pushToast({ title: "Project updated", description: updated.name, variant: "success" });
      } else {
        const created = await api.createProject({
          name: name.trim(),
          equipment_name: equipmentName.trim(),
          description: description.trim(),
          dataset_id: datasetId || null,
        });
        setActiveProjectId(created.id);
        pushToast({ title: "Project created", description: created.name, variant: "success" });
      }
      setModalOpen(false);
      await Promise.all([loadData(), refreshProjects()]);
    } catch (err) {
      pushToast({
        title: "Save failed",
        description: err instanceof Error ? err.message : "Unable to save project.",
        variant: "error",
      });
    } finally {
      setSaving(false);
    }
  };

  const handleOpenProject = (project: Project) => {
    setActiveProjectId(project.id);
    pushToast({
      title: "Project activated",
      description: `Switched workspace to "${project.name}".`,
      variant: "info",
    });
    router.push("/");
  };

  const handleArchiveToggle = async (project: Project) => {
    try {
      if (project.status === "active") {
        await api.archiveProject(project.id);
        pushToast({ title: "Project archived", description: project.name, variant: "info" });
      } else {
        await api.restoreProject(project.id);
        pushToast({ title: "Project restored", description: project.name, variant: "success" });
      }
      await Promise.all([loadData(), refreshProjects()]);
    } catch (err) {
      pushToast({
        title: "Action failed",
        description: err instanceof Error ? err.message : "Failed to update project status.",
        variant: "error",
      });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100 tracking-tight">
            Investigation Projects
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Organize equipment monitoring workspaces, associate validated datasets, and manage lifecycle status.
          </p>
        </div>
        <Button onClick={openCreateModal}>
          <Plus className="h-4 w-4" />
          New Project
        </Button>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4 flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
          <div className="relative flex-1 max-w-md">
            <Search className="h-4 w-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by project, description, or equipment..."
              className="w-full rounded-lg border border-slate-700/80 bg-navy-950 pl-9 pr-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-500/70 focus:outline-none"
            />
          </div>
          <div className="flex items-center gap-2">
            {(["all", "active", "archived"] as const).map((st) => (
              <Button
                key={st}
                size="sm"
                variant={statusFilter === st ? "primary" : "secondary"}
                onClick={() => setStatusFilter(st)}
              >
                {st.charAt(0).toUpperCase() + st.slice(1)}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      {loading ? (
        <LoadingState message="Loading investigation projects..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadData} />
      ) : projects.length === 0 ? (
        <EmptyState
          title="No Projects Match Your Filter"
          description="Create your first machine-monitoring project and link an uploaded CSV or the MetroPT-3 sample dataset."
          actionLabel="Create Project"
          onAction={openCreateModal}
        />
      ) : (
        <>
          {/* Project Cards Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {projects.map((proj) => {
              const isSelected = proj.id === activeProjectId;
              return (
                <Card
                  key={proj.id}
                  className={isSelected ? "border-cyan-500/50" : ""}
                >
                  <CardContent className="p-5 flex flex-col h-full justify-between gap-4">
                    <div className="space-y-2.5">
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <FolderKanban className="h-4 w-4 text-cyan-400 shrink-0" />
                          <h3 className="text-sm font-semibold text-slate-100 truncate">
                            {proj.name}
                          </h3>
                        </div>
                        <Badge tone={proj.status === "active" ? "success" : "neutral"}>
                          {proj.status}
                        </Badge>
                      </div>

                      <p className="text-xs text-slate-400 line-clamp-2 min-h-[2rem]">
                        {proj.description || "No investigation description provided."}
                      </p>

                      <div className="rounded-lg border border-slate-800/80 bg-navy-950/60 p-3 space-y-1.5 text-xs">
                        <div className="flex justify-between gap-2">
                          <span className="text-slate-500">Equipment:</span>
                          <span className="text-slate-200 font-medium truncate">
                            {proj.equipment_name || "Unspecified"}
                          </span>
                        </div>
                        <div className="flex justify-between gap-2">
                          <span className="text-slate-500">Dataset:</span>
                          <span className="text-cyan-300 truncate">
                            {proj.dataset_name || "Not linked"}
                          </span>
                        </div>
                        <div className="flex justify-between gap-2">
                          <span className="text-slate-500">Created:</span>
                          <span className="text-slate-300 font-mono text-[11px]">
                            {formatDateTime(proj.created_at)}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-800/70">
                      <Button
                        size="sm"
                        variant={isSelected ? "subtle" : "primary"}
                        onClick={() => handleOpenProject(proj)}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {isSelected ? "Active" : "Open"}
                      </Button>
                      <div className="flex items-center gap-1.5">
                        <Button size="sm" variant="secondary" onClick={() => openEditModal(proj)}>
                          <Edit3 className="h-3.5 w-3.5" />
                          Edit
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleArchiveToggle(proj)}
                        >
                          {proj.status === "active" ? (
                            <>
                              <Archive className="h-3.5 w-3.5" />
                              Archive
                            </>
                          ) : (
                            <>
                              <RotateCcw className="h-3.5 w-3.5" />
                              Restore
                            </>
                          )}
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          {/* Searchable Project Table */}
          <Card>
            <CardHeader title="Projects Directory" subtitle={`${projects.length} project(s) persisted in SQLite`} />
            <DataTable
              headers={[
                "Project",
                "Equipment",
                "Dataset",
                "Status",
                "Created",
                "Last Analysis",
                "Actions",
              ]}
            >
              {projects.map((p) => (
                <tr key={p.id} className="hover:bg-navy-850/40">
                  <td className="px-4 py-3 font-medium text-slate-100">{p.name}</td>
                  <td className="px-4 py-3 text-slate-300">{p.equipment_name || "—"}</td>
                  <td className="px-4 py-3 text-cyan-300">{p.dataset_name || "Unassigned"}</td>
                  <td className="px-4 py-3">
                    <Badge tone={p.status === "active" ? "success" : "neutral"}>{p.status}</Badge>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-400">
                    {formatDateTime(p.created_at)}
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-400">
                    {formatDateTime(p.last_analysis_at)}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <Button size="sm" variant="ghost" onClick={() => handleOpenProject(p)}>
                        Open
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => openEditModal(p)}>
                        Edit
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </DataTable>
          </Card>
        </>
      )}

      {/* Create / Edit Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Edit Investigation Project" : "Create Investigation Project"}
        subtitle="Persist machine monitoring metadata and dataset association to SQLite."
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            label="Project Name"
            placeholder="e.g. MetroPT-3 Air Leak Investigation"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <Input
            label="Machine / Equipment Name"
            placeholder="e.g. Train APU Air Compressor Unit #3"
            value={equipmentName}
            onChange={(e) => setEquipmentName(e.target.value)}
          />
          <Textarea
            label="Description"
            rows={3}
            placeholder="Scope of investigation, failure symptoms, or maintenance window..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <Select
            label="Associated Dataset"
            value={datasetId}
            onChange={(e) => setDatasetId(e.target.value)}
            options={[
              { value: "", label: "No dataset associated yet" },
              ...datasets.map((d) => ({
                value: d.id,
                label: `${d.name}${d.is_sample ? " [Read-Only Sample]" : ""}`,
              })),
            ]}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              {editing ? "Save Changes" : "Create Project"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
