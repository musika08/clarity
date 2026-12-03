// The panel's text, kept pure (only erasable TypeScript, no imports) so `node --test` loads it directly.

export type Model = 'lite' | 'standard' | 'auto';
export type Status = 'not_installed' | 'installed' | 'needs_reinstall';

export type Amd = {
  found: boolean;
  version: string;
  source: 'auto' | 'folder';
  message: string;
  lite: boolean; // amdvkffx64.dll is there too, so Lite and Auto can be used
  note: string;
};

export type Game = {
  id: string;
  name: string;
  source: 'steam' | 'manual';
  status: Status;
  model: Model;
  models: Model[]; // the models the AMD files allow
  frame_gen: boolean;
  exe_folder: string | null;
  warning: string;
  anticheat: string;
};

export const MODEL_LABELS: Record<Model, string> = { lite: 'Lite', standard: 'Standard', auto: 'Auto' };

export const MODEL_OPTIONS: { data: Model; label: string }[] = [
  { data: 'lite', label: 'Lite' },
  { data: 'standard', label: 'Standard' },
  { data: 'auto', label: 'Auto' },
];

export function modelOptions(allowed: Model[]): { data: Model; label: string }[] {
  return MODEL_OPTIONS.filter((o) => allowed.includes(o.data));
}

export function amdLine(amd: Pick<Amd, 'found' | 'version' | 'source'> & { lite?: boolean }): string {
  if (!amd.found) return 'AMD FSR 4 files: not found, pick folder';
  const line = amd.source === 'auto'
    ? `AMD FSR 4 files: found (driver ${amd.version})`
    : `AMD FSR 4 files: found (${amd.version})`;
  return amd.lite === false ? line + ', Standard model only' : line;
}

export function statusLine(g: Pick<Game, 'status' | 'model' | 'frame_gen'>): string {
  if (g.status === 'not_installed') return 'Not installed';
  if (g.status === 'needs_reinstall') return 'Needs reinstall';
  return `${MODEL_LABELS[g.model]}, frame gen ${g.frame_gen ? 'on' : 'off'}`;
}

export const ONLINE_NOTE =
  "Don't use OptiScaler in online games: anti-cheat can ban accounts that use it, even when Clarity shows no warning.";

export function anticheatLine(name: string): string {
  if (!name) return '';
  return `This game uses ${name}. OptiScaler can get your account banned in online play. Only install it if you play this game offline.`;
}

export const SUPPORT_URL = 'https://ko-fi.com/musika';
export const SUPPORT_LABEL = 'Support Musika on Ko-fi';
