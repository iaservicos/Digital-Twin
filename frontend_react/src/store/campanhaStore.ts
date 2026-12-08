import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { differenceInCalendarDays, format, parseISO } from 'date-fns';
import { ptBR } from 'date-fns/locale';
import { api } from '../services/api';

let inflightCampanhasPromise: Promise<Campanha[]> | null = null;
let lastCampanhasFetchedAt = 0;
const CAMPANHAS_CACHE_TTL_MS = 30_000;

export interface Campanha {
  idCampanha: number;
  dataInicio: string;
  dataFim: string;
  ativa: boolean;
  duracaoMeses: number;
}

export interface CampanhaMeta {
  idCampanha?: number;
  nomeCampanha?: string;
  tema?: string;
  totalParticipantes?: number;
  participantesAtivos?: number;
  duracaoDias?: number;
  diasRestantes?: number;
  progressoTempo?: number;
  dataInicio?: string;
  dataFim?: string;
  duracaoMeses?: number;
}

interface CampanhaState {
  campanhas: Campanha[];
  selectedCampanha: Campanha | null;
  isManualSelection: boolean;
  setCampanhas: (campanhas: Campanha[]) => void;
  setSelectedCampanha: (campanha: Campanha | null, isManual?: boolean) => void;
  syncCampanhasFromApi: (campanhas: Campanha[]) => void;
  fetchCampanhasOnce: (forceRefresh?: boolean) => Promise<Campanha[]>;
  resetCampanhaSelection: () => void;
}

export const useCampanhaStore = create<CampanhaState>()(
  persist(
    (set, get) => ({
      campanhas: [],
      selectedCampanha: null,
      isManualSelection: false,
      setCampanhas: (campanhas) => set({ campanhas }),
      setSelectedCampanha: (campanha, isManual = false) =>
        set({ selectedCampanha: campanha, isManualSelection: isManual }),
      syncCampanhasFromApi: (campanhas) => {
        if (!Array.isArray(campanhas) || campanhas.length === 0) {
          set({ campanhas: [] });
          return;
        }
        const { selectedCampanha, isManualSelection } = get();
        const activeInDb = campanhas.find((c) => c.ativa);
        const storedInDb = selectedCampanha
          ? campanhas.find((c) => c.idCampanha === selectedCampanha.idCampanha) || null
          : null;

        // Preserve explicit user selection of a historical (ended) campaign across navigation/reloads.
        if (!storedInDb || (!isManualSelection && !storedInDb.ativa && activeInDb)) {
          set({
            campanhas,
            selectedCampanha: activeInDb || campanhas[0],
            isManualSelection: false,
          });
          return;
        }

        set({ campanhas, selectedCampanha: storedInDb });
      },
      fetchCampanhasOnce: async (forceRefresh = false) => {
        const current = get().campanhas;
        const now = Date.now();
        if (!forceRefresh && current.length > 0 && now - lastCampanhasFetchedAt < CAMPANHAS_CACHE_TTL_MS) {
          return current;
        }
        if (inflightCampanhasPromise) {
          return inflightCampanhasPromise;
        }
        inflightCampanhasPromise = api
          .get<Campanha[]>('/campanha/todas')
          .then((res) => {
            const lista = Array.isArray(res.data) ? res.data : [];
            if (lista.length > 0) {
              get().syncCampanhasFromApi(lista);
              lastCampanhasFetchedAt = Date.now();
            }
            return lista;
          })
          .finally(() => {
            inflightCampanhasPromise = null;
          });
        return inflightCampanhasPromise;
      },
      resetCampanhaSelection: () => {
        lastCampanhasFetchedAt = 0;
        set({ selectedCampanha: null, isManualSelection: false });
      },
    }),
    {
      name: 'campanha-storage',
    }
  )
);

/**
 * Resolves effective campaign boundaries giving precedence to `selectedCampanha`
 * whenever the user switches to a historical campaign.
 */
export function resolveEffectiveCampanhaMeta(
  selectedCampanha: Campanha | null,
  activeCampanhaInfo: CampanhaMeta | null
) {
  if (!selectedCampanha) {
    return {
      campanhaId: activeCampanhaInfo?.idCampanha,
      dataInicioCampanha: activeCampanhaInfo?.dataInicio,
      dataFimCampanha: activeCampanhaInfo?.dataFim,
      campanhaInfoEfetiva: activeCampanhaInfo,
    };
  }

  const isSameAsActive =
    activeCampanhaInfo?.idCampanha !== undefined &&
    activeCampanhaInfo.idCampanha === selectedCampanha.idCampanha;

  if (isSameAsActive && activeCampanhaInfo) {
    return {
      campanhaId: selectedCampanha.idCampanha,
      dataInicioCampanha: activeCampanhaInfo.dataInicio || selectedCampanha.dataInicio,
      dataFimCampanha: activeCampanhaInfo.dataFim || selectedCampanha.dataFim,
      campanhaInfoEfetiva: activeCampanhaInfo,
    };
  }

  let nomeCampanha = `Campanha #${selectedCampanha.idCampanha}`;
  let duracaoDias = 30;
  let diasRestantes = 0;
  let progressoTempo = selectedCampanha.ativa ? 0 : 100;

  try {
    const iniDate = parseISO(selectedCampanha.dataInicio);
    const fimDate = parseISO(selectedCampanha.dataFim);
    const mesCap = format(iniDate, 'MMMM yyyy', { locale: ptBR });
    nomeCampanha = `Campanha ${mesCap.charAt(0).toUpperCase()}${mesCap.slice(1)}`;
    duracaoDias = Math.max(1, differenceInCalendarDays(fimDate, iniDate) + 1);
    if (selectedCampanha.ativa) {
      const rest = Math.max(0, differenceInCalendarDays(fimDate, new Date()) + 1);
      diasRestantes = rest;
      progressoTempo = Math.round(((duracaoDias - rest) / duracaoDias) * 1000) / 10;
    }
  } catch {
    // fallback already set
  }

  return {
    campanhaId: selectedCampanha.idCampanha,
    dataInicioCampanha: selectedCampanha.dataInicio,
    dataFimCampanha: selectedCampanha.dataFim,
    campanhaInfoEfetiva: {
      idCampanha: selectedCampanha.idCampanha,
      nomeCampanha,
      tema: selectedCampanha.ativa ? activeCampanhaInfo?.tema : 'Histórico Encerrado',
      totalParticipantes: activeCampanhaInfo?.totalParticipantes,
      participantesAtivos: activeCampanhaInfo?.participantesAtivos,
      duracaoDias,
      diasRestantes,
      progressoTempo,
      dataInicio: selectedCampanha.dataInicio,
      dataFim: selectedCampanha.dataFim,
      duracaoMeses: selectedCampanha.duracaoMeses,
    } as CampanhaMeta,
  };
}
