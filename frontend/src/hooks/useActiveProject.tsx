"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Project } from "@/types/api";

interface ActiveProjectContextValue {
  projects: Project[];
  activeProjectId: string | null;
  setActiveProjectId: (id: string | null) => void;
  refreshProjects: () => Promise<void>;
  loadingProjects: boolean;
}

const STORAGE_KEY = "causaltwin_active_project_id";

const ActiveProjectContext = createContext<ActiveProjectContextValue | null>(null);

export function ActiveProjectProvider({ children }: { children: React.ReactNode }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectIdState] = useState<string | null>(null);
  const [loadingProjects, setLoadingProjects] = useState(true);

  const setActiveProjectId = useCallback((id: string | null) => {
    setActiveProjectIdState(id);
    if (typeof window !== "undefined") {
      if (id) window.localStorage.setItem(STORAGE_KEY, id);
      else window.localStorage.removeItem(STORAGE_KEY);
    }
  }, []);

  const refreshProjects = useCallback(async () => {
    setLoadingProjects(true);
    try {
      const list = await api.listProjects();
      setProjects(list);
      const saved =
        typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null;
      if (saved && list.some((p) => p.id === saved)) {
        setActiveProjectIdState(saved);
      } else {
        const firstActive = list.find((p) => p.status === "active") || list[0] || null;
        setActiveProjectIdState(firstActive ? firstActive.id : null);
      }
    } catch {
      // Handled gracefully per page
    } finally {
      setLoadingProjects(false);
    }
  }, []);

  useEffect(() => {
    refreshProjects();
  }, [refreshProjects]);

  return (
    <ActiveProjectContext.Provider
      value={{
        projects,
        activeProjectId,
        setActiveProjectId,
        refreshProjects,
        loadingProjects,
      }}
    >
      {children}
    </ActiveProjectContext.Provider>
  );
}

export function useActiveProject() {
  const ctx = useContext(ActiveProjectContext);
  if (!ctx) throw new Error("useActiveProject must be used within ActiveProjectProvider");
  return ctx;
}
