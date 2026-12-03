import { callable, definePlugin, openFilePicker, toaster } from '@decky/api';
import { ButtonItem, Focusable, Navigation, PanelSection, PanelSectionRow, ToggleField, staticClasses } from '@decky/ui';
import { useEffect, useRef, useState } from 'react';
import { FaCheck, FaEye } from 'react-icons/fa';
import { PickerOption, choose, focusIndex, pressCancel, pressRow, rowValue } from './picker';
import { Amd, Game, Model, ONLINE_NOTE, SUPPORT_LABEL, SUPPORT_URL, amdLine, anticheatLine, modelOptions, statusLine } from './view';

type Reply = { ok: boolean; message: string };
type Overview = Reply & { amd: Amd; build: string; amd_folder: string; games: Game[] };

// A rejected call (the backend raised, or Decky lost the connection) becomes a failed reply, so the panel always
// shows a message instead of silently doing nothing.
function safe<A extends unknown[], R extends Reply>(fn: (...args: A) => Promise<R>): (...args: A) => Promise<R> {
  return async (...args: A) => {
    try {
      return await fn(...args);
    } catch (e) {
      return { ok: false, message: 'Clarity backend error: ' + String(e) } as R;
    }
  };
}

const getOverview = safe(callable<[], Overview>('get_overview'));
const getGame = safe(callable<[id: string], Reply & { game?: Game }>('get_game'));
const installGame = safe(callable<[id: string, confirmed?: boolean], Reply & { needs_confirm?: boolean }>('install_game'));
const removeGame = safe(callable<[id: string], Reply>('remove_game'));
const setModel = safe(callable<[id: string, model: Model], Reply>('set_model'));
const setFrameGen = safe(callable<[id: string, on: boolean], Reply>('set_frame_gen'));
const setExeFolder = safe(callable<[id: string, folder: string], Reply>('set_exe_folder'));
const addGame = safe(callable<[folder: string], Reply & { id?: string }>('add_game'));
const forgetGame = safe(callable<[id: string], Reply>('forget_game'));
const setAmdSource = safe(callable<[source: 'auto' | 'folder', folder: string | null], Reply>('set_amd_source'));
const updateAmdDriver = safe(callable<[], Reply>('update_amd_driver'));


const FOLDER = 1; // FileSelectionType.FOLDER (a const enum in @decky/api's types)

async function pickFolder(start: string | null): Promise<string | null> {
  try {
    const r = await openFilePicker(FOLDER, start || 'C:\\', false, true);
    return r.realpath || r.path || null;
  } catch {
    return null; // closed without a choice
  }
}

function Note({ text, color }: { text: string; color?: string }) {
  if (!text) return null;
  return (
    <PanelSectionRow>
      <div style={{ fontSize: '12px', color: color || '#dcdedf', whiteSpace: 'normal' }}>{text}</div>
    </PanelSectionRow>
  );
}


// Full-width inline picker: the row "Label  Value ▾" expands its options as rows underneath, inside the panel
// (Decky's DropdownItem opens Steam's separate popup window). Choosing an option applies it and collapses; B or
// the row again collapses without a change. Controller focus moves to the current option on open, back on close.
function InlinePicker<T>(props: {
  label: string;
  options: PickerOption<T>[];
  value: T;
  disabled?: boolean;
  // Row value when the current value is not one of the options (e.g. "Set in Windows").
  unknownText?: string;
  onChange: (v: T) => void;
}) {
  const { label, options, value, disabled, onChange } = props;
  const [open, setOpen] = useState(false);
  const rowRef = useRef<HTMLDivElement>(null);
  const optionRefs = useRef<(HTMLDivElement | null)[]>([]);
  const wasOpen = useRef(false);
  const target = focusIndex(options, value, open);

  useEffect(() => {
    if (disabled && open) setOpen(false);
  }, [disabled, open]);

  useEffect(() => {
    if (open) optionRefs.current[target]?.focus();
    else if (wasOpen.current) rowRef.current?.focus();
    wasOpen.current = open;
  }, [open]);

  const toggle = () => setOpen((o) => pressRow(o, !!disabled));
  const cancel = (evt: CustomEvent) => {
    const r = pressCancel(open);
    if (!r.handled) return;
    // Collapse only; the menu must not close.
    evt.preventDefault();
    evt.stopPropagation();
    setOpen(r.open);
  };
  const pick = (v: T) => {
    const r = choose(value, v);
    setOpen(r.open);
    if (r.apply) onChange(v);
  };

  const rowStyle = {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: '8px',
    width: '100%',
    boxSizing: 'border-box' as const,
    padding: '8px 10px',
    borderRadius: '2px',
    background: 'rgba(255, 255, 255, 0.06)',
    color: disabled ? '#8b929a' : '#dcdedf',
    fontSize: '14px',
  };
  return (
    <Focusable style={{ width: '100%' }} flow-children="column">
      <Focusable
        ref={rowRef}
        style={rowStyle}
        onActivate={toggle}
        onClick={toggle}
        onCancelButton={cancel}
        onOKActionDescription={open ? 'Close' : 'Choose'}
      >
        <span style={{ whiteSpace: 'nowrap' }}>{label}</span>
        <span style={{ color: disabled ? '#8b929a' : '#ffffff', whiteSpace: 'nowrap' }}>{options.some((o) => o.data === value) || !props.unknownText
            ? rowValue(options, value, open)
            : props.unknownText + (open ? ' ▴' : ' ▾')}
        </span>
      </Focusable>
      {open &&
        options.map((o, i) => {
          const current = o.data === value;
          return (
            <Focusable
              key={String(o.data)}
              ref={(el: HTMLDivElement | null) => {
                optionRefs.current[i] = el;
              }}
              preferredFocus={i === target}
              style={{
                ...rowStyle,
                marginTop: '2px',
                paddingLeft: '18px',
                background: current ? 'rgba(26, 159, 255, 0.25)' : 'rgba(255, 255, 255, 0.03)',
              }}
              onActivate={() => pick(o.data)}
              onClick={() => pick(o.data)}
              onCancelButton={cancel}
              onCancelActionDescription="Close"
            >
              <span>{o.label}</span>
              <span style={{ width: '16px', textAlign: 'right' }}>{current ? <FaCheck size={12} /> : null}</span>
            </Focusable>
          );
        })}
    </Focusable>
  );
}

function show<R extends Reply>(r: R): R {
  if (!r.ok) toaster.toast({ title: 'Clarity', body: r.message });
  return r;
}

function GamePage(props: { id: string; onBack: () => void; onChanged: () => void }) {
  const [game, setGame] = useState<Game | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<Reply | null>(null);
  // Set while an anti-cheat game waits for the user to tap Install anyway or Cancel.
  const [confirm, setConfirm] = useState<string | null>(null);

  const load = async () => {
    const r = await getGame(props.id);
    if (r.ok && r.game) setGame(r.game);
    else show(r);
  };
  useEffect(() => {
    load();
  }, [props.id]);

  const act = async (call: () => Promise<Reply>) => {
    setBusy(true);
    try {
      setNote(show(await call()));
      await load();
      props.onChanged();
    } finally {
      setBusy(false);
    }
  };

  if (!game) {
    return (
      <PanelSection title="Clarity">
        <Note text="Loading..." />
      </PanelSection>
    );
  }
  const installed = game.status !== 'not_installed';
  return (
    <PanelSection title={game.name}>
      <PanelSectionRow>
        <ButtonItem layout="below" onClick={props.onBack}>
          Back
        </ButtonItem>
      </PanelSectionRow>
      <Note text={statusLine(game)} />
      <PanelSectionRow>
        <ButtonItem
          layout="below"
          disabled={busy || !game.exe_folder}
          onClick={() =>
            act(async () => {
              if (installed) return removeGame(game.id);
              const r = await installGame(game.id);
              if (r.needs_confirm) {
                setConfirm(r.message);
                return { ok: true, message: '' };
              }
              return r;
            })
          }
        >
          {installed ? 'Remove OptiScaler' : 'Install OptiScaler'}
        </ButtonItem>
      </PanelSectionRow>
      <PanelSectionRow>
        <InlinePicker
          label="FSR 4 model"
          options={modelOptions(game.models)}
          value={game.model}
          disabled={busy}
          onChange={(m: Model) => act(() => setModel(game.id, m))}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField
          label="Frame generation"
          checked={game.frame_gen}
          disabled={busy}
          onChange={(on: boolean) => act(() => setFrameGen(game.id, on))}
        />
      </PanelSectionRow>
      <Note text={'Game folder: ' + (game.exe_folder || 'not found')} />
      <PanelSectionRow>
        <ButtonItem
          layout="below"
          disabled={busy || installed}
          onClick={async () => {
            const folder = await pickFolder(game.exe_folder);
            if (folder) await act(() => setExeFolder(game.id, folder));
          }}
        >
          Change game folder
        </ButtonItem>
      </PanelSectionRow>
      {game.source === 'manual' && (
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={busy || installed}
            onClick={async () => {
              const r = show(await forgetGame(game.id));
              if (r.ok) {
                props.onChanged();
                props.onBack();
              }
            }}
          >
            Remove from list
          </ButtonItem>
        </PanelSectionRow>
      )}
      {confirm && (
        <>
          <Note text={confirm} color="#ff6b6b" />
          <PanelSectionRow>
            <ButtonItem
              layout="below"
              disabled={busy}
              onClick={() => {
                setConfirm(null);
                act(() => installGame(game.id, true));
              }}
            >
              Install anyway
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below" disabled={busy} onClick={() => setConfirm(null)}>
              Cancel
            </ButtonItem>
          </PanelSectionRow>
        </>
      )}
      {!confirm && <Note text={anticheatLine(game.anticheat)} color="#ff6b6b" />}
      <Note text={game.warning} color="#ffb74d" />
      {note && <Note text={note.message} color={note.ok ? '#8bc34a' : '#ff6b6b'} />}
      <Note text="Changes apply the next time the game starts." color="#8b929a" />
    </PanelSection>
  );
}

function Content() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [page, setPage] = useState<string | null>(null);

  const load = async () => {
    const r = await getOverview();
    if (r.ok) setOverview(r);
    else show(r);
  };
  useEffect(() => {
    load();
  }, []);

  if (page) return <GamePage id={page} onBack={() => setPage(null)} onChanged={load} />;
  if (!overview) {
    return (
      <PanelSection title="Clarity">
        <Note text="Loading..." />
      </PanelSection>
    );
  }
  const amd = overview.amd;
  return (
    <>
      <PanelSection>
        <Note text={amdLine(amd)} color={amd.found ? '#8bc34a' : '#ff6b6b'} />
        {!amd.found && amd.message && <Note text={amd.message} color="#8b929a" />}
        {amd.found && amd.note && <Note text={amd.note} color="#8b929a" />}
      </PanelSection>
      <PanelSection title="Games">
        {overview.games.length === 0 && <Note text="No games found. Use Add game for games outside Steam." />}
        {overview.games.map((g) => (
          <PanelSectionRow key={g.id}>
            <ButtonItem
              layout="below"
              description={statusLine(g) + (g.anticheat ? ' · Uses anti-cheat' : '') + (g.warning ? ' · ' + g.warning : '')}
              onClick={() => setPage(g.id)}
            >
              {g.name}
            </ButtonItem>
          </PanelSectionRow>
        ))}
        <Note text={ONLINE_NOTE} color="#ffb74d" />
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            onClick={async () => {
              const folder = await pickFolder(null);
              if (!folder) return;
              const r = show(await addGame(folder));
              await load();
              if (r.ok && r.id) setPage(r.id);
            }}
          >
            Add game
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
      <PanelSection title="Settings">
        <PanelSectionRow>
          <ToggleField
            label="AMD files from the driver"
            description={amd.source === 'auto' ? 'Found automatically' : 'From ' + overview.amd_folder}
            checked={amd.source === 'auto'}
            onChange={async (on: boolean) => {
              show(await setAmdSource(on ? 'auto' : 'folder', null));
              await load();
            }}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            onClick={async () => {
              const folder = await pickFolder(overview.amd_folder);
              if (!folder) return;
              show(await setAmdSource('folder', folder));
              await load();
            }}
          >
            Pick AMD files folder
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            description="Opens AMD's driver updater. The driver brings the FSR 4 files."
            onClick={async () => {
              const r = await updateAmdDriver();
              toaster.toast({ title: 'Clarity', body: r.message, duration: 15000 });
            }}
          >
            Update AMD driver
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            onClick={async () => {
              show(await setAmdSource(amd.source, null));
              await load();
            }}
          >
            Check AMD files again
          </ButtonItem>
        </PanelSectionRow>
        <Note text={'Packed OptiScaler: ' + (overview.build || 'missing')} color="#8b929a" />
      </PanelSection>
      <PanelSection>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => Navigation.NavigateToExternalWeb(SUPPORT_URL)}>
            {SUPPORT_LABEL}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    </>
  );
}

export default definePlugin(() => ({
  name: 'Clarity',
  titleView: <div className={staticClasses.Title}>Clarity</div>,
  content: <Content />,
  icon: <FaEye />,
}));
