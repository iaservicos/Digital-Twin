import { create } from 'zustand';
import { api } from '../services/api';
import { toTitleCase } from '../utils/stringFormatters';

export interface SupervisorBaseItem {
  ctCodigo: string;
  nomeBase: string;
  torreLabel?: string | null;
  tipoAtp?: string;
  isTeste?: boolean;
  cidade?: string | null;
  uf?: string | null;
  cidades?: string[];
  label: string;
}

export interface SupervisorContextoData {
  isSupervisor: boolean;
  isModerador: boolean;
  isCoordenador: boolean;
  idSupervisor: number | null;
  isTeste: boolean;
  bases: SupervisorBaseItem[];
}

export interface SupervisorCityOption {
  key: string;
  ctCodigo: string;
  cidade: string | null;
  displayLabel: string;
  baseLabel: string;
}

export interface AnchorRect {
  top: number;
  left: number;
  width: number;
  height: number;
  bottom: number;
  right: number;
}

export function buildSupervisorCityOptions(bases: SupervisorBaseItem[]): SupervisorCityOption[] {
  const raw: Array<{ ctCodigo: string; cidade: string | null; baseCityUpper: string; baseLabel: string }> = [];
  const seenKeys = new Set<string>();

  for (const base of bases) {
    const cidades =
      base.cidades && base.cidades.length > 0
        ? base.cidades
        : base.cidade
        ? [base.cidade]
        : [];

    if (cidades.length === 0) {
      const key = `${base.ctCodigo}::`;
      if (!seenKeys.has(key)) {
        seenKeys.add(key);
        raw.push({
          ctCodigo: base.ctCodigo,
          cidade: null,
          baseCityUpper: base.nomeBase.toUpperCase(),
          baseLabel: base.nomeBase,
        });
      }
      continue;
    }

    for (const cid of cidades) {
      const cidUp = cid.trim().toUpperCase();
      const key = `${base.ctCodigo}::${cidUp}`;
      if (seenKeys.has(key)) continue;
      seenKeys.add(key);
      raw.push({
        ctCodigo: base.ctCodigo,
        cidade: cid.trim(),
        baseCityUpper: cidUp,
        baseLabel: base.nomeBase,
      });
    }
  }

  // Conta colisões de mesmo nome de cidade entre CTs distintos para desambiguar apenas se necessário
  const nameCounts = new Map<string, number>();
  for (const r of raw) {
    nameCounts.set(r.baseCityUpper, (nameCounts.get(r.baseCityUpper) || 0) + 1);
  }

  return raw.map((r) => {
    const cityName = r.cidade ? toTitleCase(r.cidade) : toTitleCase(r.baseLabel);
    const hasCollision = (nameCounts.get(r.baseCityUpper) || 0) > 1;
    const displayLabel = hasCollision && r.cidade ? `${cityName} (${toTitleCase(r.baseLabel)})` : cityName;
    return {
      key: `${r.ctCodigo}::${r.cidade || ''}`,
      ctCodigo: r.ctCodigo,
      cidade: r.cidade,
      displayLabel,
      baseLabel: r.baseLabel,
    };
  });
}

interface SupervisorScopeState {
  selectedBase: string | null;
  selectedCidade: string | null;
  contexto: SupervisorContextoData | null;
  loadingContexto: boolean;
  isSidebarExpanded: boolean;
  isBaseMenuOpen: boolean;
  menuAnchorRect: AnchorRect | null;
  fetchContexto: (force?: boolean, idSupervisor?: number | null) => Promise<void>;
  setSelectedBase: (ctCodigo: string | null, cidade?: string | null) => void;
  setSelectedCidade: (cidade: string | null) => void;
  setSidebarExpanded: (expanded: boolean) => void;
  toggleSidebarExpanded: () => void;
  openBaseMenu: (rect?: DOMRect | null) => void;
  closeBaseMenu: () => void;
  toggleBaseMenu: (rect?: DOMRect | null) => void;
  resetScope: () => void;
}

function toAnchorRect(rect?: DOMRect | null): AnchorRect | null {
  if (!rect) return null;
  return {
    top: rect.top,
    left: rect.left,
    width: rect.width,
    height: rect.height,
    bottom: rect.bottom,
    right: rect.right,
  };
}

export const useSupervisorScopeStore = create<SupervisorScopeState>((set, get) => ({
  selectedBase: null,
  selectedCidade: null,
  contexto: null,
  loadingContexto: false,
  isSidebarExpanded: false,
  isBaseMenuOpen: false,
  menuAnchorRect: null,

  fetchContexto: async (force = false, idSupervisor = null) => {
    const { contexto, loadingContexto } = get();
    const targetId = idSupervisor ?? null;
    const sameTarget = Boolean(contexto) && (contexto?.idSupervisor ?? null) === targetId;
    if (loadingContexto) return;
    if (contexto && !force && sameTarget) return;

    set({ loadingContexto: true });
    try {
      const res = await api.get('/dashboard/supervisao/contexto', {
        params: targetId ? { idSupervisor: targetId } : undefined,
      });
      const data: SupervisorContextoData = res.data;
      const isChangingScope =
        Boolean(contexto) && (contexto?.idSupervisor ?? null) !== (data?.idSupervisor ?? null);
      const currentBase = isChangingScope ? null : get().selectedBase;
      const validBases = new Set((data?.bases || []).map((b) => b.ctCodigo));
      const nextBase = currentBase && validBases.has(currentBase) ? currentBase : null;
      set({
        contexto: data,
        selectedBase: nextBase,
        selectedCidade: nextBase === currentBase && !isChangingScope ? get().selectedCidade : null,
        loadingContexto: false,
      });
    } catch (err) {
      console.warn('Falha ao carregar contexto do supervisor:', err);
      set({ loadingContexto: false });
    }
  },

  setSelectedBase: (ctCodigo, cidade = null) =>
    set({
      selectedBase: ctCodigo,
      selectedCidade: ctCodigo ? cidade : null,
    }),

  setSelectedCidade: (cidade) => set({ selectedCidade: cidade }),

  setSidebarExpanded: (expanded) => set({ isSidebarExpanded: expanded }),

  toggleSidebarExpanded: () =>
    set((state) => ({ isSidebarExpanded: !state.isSidebarExpanded })),

  openBaseMenu: (rect) =>
    set({
      isBaseMenuOpen: true,
      menuAnchorRect: toAnchorRect(rect),
    }),

  closeBaseMenu: () => set({ isBaseMenuOpen: false }),

  toggleBaseMenu: (rect) =>
    set((state) => ({
      isBaseMenuOpen: !state.isBaseMenuOpen,
      menuAnchorRect: rect ? toAnchorRect(rect) : state.menuAnchorRect,
    })),

  resetScope: () =>
    set({
      selectedBase: null,
      selectedCidade: null,
      contexto: null,
      loadingContexto: false,
      isSidebarExpanded: false,
      isBaseMenuOpen: false,
      menuAnchorRect: null,
    }),
}));
