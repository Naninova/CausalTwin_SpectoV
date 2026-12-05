"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Database, Save, Sliders, User } from "lucide-react";
import { api } from "@/lib/api";
import { formatBytes } from "@/lib/format";
import { useToast } from "@/hooks/useToast";
import type { AppSettings } from "@/types/api";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/FormControls";
import { Badge } from "@/components/ui/Badge";
import { ErrorState, LoadingState } from "@/components/ui/States";

export default function SettingsPage() {
  const { pushToast } = useToast();
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSettings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getSettings();
      setSettings(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load application settings.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSaving(true);
    try {
      const updated = await api.updateSettings({
        user_profile: settings.user_profile,
        application_preferences: settings.application_preferences,
        model_configuration: settings.model_configuration,
      });
      setSettings(updated);
      pushToast({ title: "Settings saved", description: "Updated in SQLite database.", variant: "success" });
    } catch (err) {
      pushToast({
        title: "Save failed",
        description: err instanceof Error ? err.message : "Unable to update settings.",
        variant: "error",
      });
    } finally {
      setSaving(false);
    }
  };

  if (loading && !settings) return <LoadingState message="Loading system settings..." />;
  if (error) return <ErrorState message={error} onRetry={loadSettings} />;
  if (!settings) return null;

  return (
    <form onSubmit={handleSave} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100 tracking-tight">Settings</h1>
          <p className="mt-1 text-sm text-slate-400">
            Configure engineer profile, dataset thresholds, model defaults, and inspect local storage.
          </p>
        </div>
        <Button type="submit" loading={saving}>
          <Save className="h-4 w-4" />
          Save Settings
        </Button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader
            title="Engineer Profile"
            subtitle="Local workspace identity (no fake authentication claimed)"
            action={<User className="h-4 w-4 text-cyan-400" />}
          />
          <CardContent className="space-y-4">
            <Input
              label="Display Name"
              value={settings.user_profile.display_name}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  user_profile: { ...settings.user_profile, display_name: e.target.value },
                })
              }
            />
            <Input
              label="Role"
              value={settings.user_profile.role}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  user_profile: { ...settings.user_profile, role: e.target.value },
                })
              }
            />
            <Input
              label="Organization"
              value={settings.user_profile.organization}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  user_profile: { ...settings.user_profile, organization: e.target.value },
                })
              }
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader
            title="Dataset & Model Defaults"
            subtitle="Thresholds applied across validation and upcoming ML pipelines"
            action={<Sliders className="h-4 w-4 text-violet-400" />}
          />
          <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Timestamp Gap Threshold (sec)"
              type="number"
              value={settings.application_preferences.timestamp_gap_threshold_seconds}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  application_preferences: {
                    ...settings.application_preferences,
                    timestamp_gap_threshold_seconds: Number(e.target.value) || 310,
                  },
                })
              }
            />
            <Input
              label="Preview Rows Limit"
              type="number"
              min={5}
              max={25}
              value={settings.application_preferences.default_preview_rows}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  application_preferences: {
                    ...settings.application_preferences,
                    default_preview_rows: Number(e.target.value) || 15,
                  },
                })
              }
            />
            <Input
              label="Isolation Forest Contamination"
              type="number"
              step="0.005"
              value={settings.model_configuration.anomaly_contamination}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  model_configuration: {
                    ...settings.model_configuration,
                    anomaly_contamination: Number(e.target.value) || 0.02,
                  },
                })
              }
            />
            <Input
              label="Correlation Threshold |r|"
              type="number"
              step="0.05"
              value={settings.model_configuration.correlation_threshold}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  model_configuration: {
                    ...settings.model_configuration,
                    correlation_threshold: Number(e.target.value) || 0.4,
                  },
                })
              }
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader
            title="Data Storage & Integrity"
            subtitle="SQLite persistence and read-only MetroPT-3 source locations"
            action={<Database className="h-4 w-4 text-blue-400" />}
          />
          <CardContent className="space-y-2.5 text-xs">
            <div className="flex justify-between gap-4 border-b border-slate-800/80 pb-2">
              <span className="text-slate-400">SQLite Database</span>
              <span className="font-mono text-slate-200 truncate max-w-xs">
                {settings.storage_info.database_path}
              </span>
            </div>
            <div className="flex justify-between gap-4 border-b border-slate-800/80 pb-2">
              <span className="text-slate-400">Database Size</span>
              <span className="font-mono text-slate-200">
                {formatBytes(settings.storage_info.database_size_bytes)}
              </span>
            </div>
            <div className="flex justify-between gap-4 border-b border-slate-800/80 pb-2">
              <span className="text-slate-400">Uploaded Datasets</span>
              <span className="font-mono text-slate-200">
                {settings.storage_info.uploaded_file_count} file(s) (
                {formatBytes(settings.storage_info.uploaded_total_bytes)})
              </span>
            </div>
            <div className="flex justify-between gap-4">
              <span className="text-slate-400">MetroPT-3 Sample</span>
              <Badge tone={settings.storage_info.sample_dataset_exists ? "success" : "danger"}>
                {settings.storage_info.sample_dataset_exists ? "Present (Read-Only)" : "Missing"}
              </Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader title="About CausalTwin" subtitle={settings.about.tagline} />
          <CardContent className="space-y-2.5 text-xs text-slate-300">
            <p>
              <span className="text-slate-400">Version: </span>
              <span className="font-mono text-cyan-300">v{settings.about.version}</span>
            </p>
            <p>
              <span className="text-slate-400">Workflow: </span>
              <span className="font-mono">{settings.about.workflow}</span>
            </p>
            <p>
              <span className="text-slate-400">Security Note: </span>
              {settings.about.authentication}
            </p>
          </CardContent>
        </Card>
      </div>
    </form>
  );
}
