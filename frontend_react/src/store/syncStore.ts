import { create } from 'zustand';
import { api } from '../services/api';

export interface TableStatus {
  status: 'pending' | 'processing' | 'success' | 'failed';
  rows: number;
  seconds?: number;
}

export interface SyncTracker {
  status: 'idle' | 'processing' | 'success' | 'failed';
  progress: number;
  step: string;
  current_table: string | null;
  tables: {
    chamados: TableStatus;
    reincidentes: TableStatus;
    pecas: TableStatus;
  };
  estimated_seconds_remaining: number;
  elapsed_seconds: number;
  total_rows: number;
  error?: string | null;
  periodo?: {
    data_inicio: string | null;
    data_fim: string | null;
  };
  start_timestamp?: string | null;
}

interface SyncStore {
  tracker: SyncTracker;
  isWidgetDismissed: boolean;
  dismissWidget: () => void;
  resetWidget: () => void;
  fetchStatus: () => Promise<void>;
  triggerSync: (data_inicio: string, data_fim: string) => Promise<void>;
  triggerCampaignRecalculation: (apiToken: string | null) => Promise<void>;
  triggerIncrementalCampaignSync: () => Promise<void>;
  triggerFullCampaignSync: () => Promise<void>;
  executeStepPipeline: (data_inicio?: string, data_fim?: string) => Promise<void>;
  tickSeconds: () => void;
}

// Funções utilitárias de compatibilidade
export const getPythonHeaders = () => ({});
export const getStatusApiUrl = () => '';
export const getDataIngestApiUrl = () => '';
export const getPythonApiUrl = () => '';

const initialTracker: SyncTracker = {
  status: 'idle',
  progress: 0,
  step: 'Pronto para iniciar',
  current_table: null,
  tables: {
    chamados: { status: 'pending', rows: 0 },
    reincidentes: { status: 'pending', rows: 0 },
    pecas: { status: 'pending', rows: 0 }
  },
  estimated_seconds_remaining: 0,
  elapsed_seconds: 0,
  total_rows: 0,
  error: null
};

export const useSyncStore = create<SyncStore>((set, get) => ({
  tracker: initialTracker,
  isWidgetDismissed: false,

  dismissWidget: () => set({ isWidgetDismissed: true }),
  resetWidget: () => set({ tracker: initialTracker, isWidgetDismissed: false }),

  // Ticker de 1 segundo para contagem regressiva em tempo real no frontend
  tickSeconds: () => {
    const current = get().tracker;
    if (current.status === 'processing') {
      set({
        tracker: {
          ...current,
          elapsed_seconds: Number((current.elapsed_seconds + 1).toFixed(1)),
          estimated_seconds_remaining: Math.max(0, current.estimated_seconds_remaining - 1)
        }
      });
    }
  },

  fetchStatus: async () => {
    try {
      const res = await api.get('/sync/status', { timeout: 10000 }).catch((err) => {
        if (err.response?.status === 403) {
          // Usuário sem privilégio de moderador: silencia e ignora
          return null;
        }
        return null;
      });

      if (res?.data) {
        const data = res.data;
        if (data.status === 'processing') {
          set({ tracker: data, isWidgetDismissed: false });
        } else if (data.status === 'success' || data.status === 'failed' || data.status === 'idle') {
          set({ tracker: data });
        }
      }
    } catch (err) {
      console.error('Erro ao consultar status da sincronização:', err);
    }
  },

  // 1. Sincronização Incremental Diária (Databricks -> Postgres -> KPIs)
  triggerIncrementalCampaignSync: async () => {
    set({
      isWidgetDismissed: false,
      tracker: {
        ...initialTracker,
        status: 'processing',
        progress: 10,
        step: 'Iniciando atualização incremental da campanha...',
        estimated_seconds_remaining: 35
      }
    });

    try {
      await api.post('/sync/campanha/incremental');
      await get().fetchStatus();
    } catch (error: any) {
      console.error('Erro no sync incremental:', error);
      const errDetail = error.response?.data?.detail || error.message || 'Falha ao iniciar sincronização';
      set({
        tracker: {
          ...get().tracker,
          status: 'failed',
          progress: 0,
          step: `Falha na sincronização: ${errDetail}`,
          error: errDetail,
          estimated_seconds_remaining: 0
        }
      });
      try {
        await api.post('/sync/status/abort', { error: errDetail }).catch(() => null);
      } catch {}
      throw error;
    }
  },

  // 2. Sincronização Completa Semanal (Reingestão completa + Recálculo)
  triggerFullCampaignSync: async () => {
    set({
      isWidgetDismissed: false,
      tracker: {
        ...initialTracker,
        status: 'processing',
        progress: 10,
        step: 'Iniciando sincronização completa da campanha...',
        estimated_seconds_remaining: 60
      }
    });

    try {
      await api.post('/sync/campanha/completa');
      await get().fetchStatus();
    } catch (error: any) {
      console.error('Erro no sync completo:', error);
      const errDetail = error.response?.data?.detail || error.message || 'Falha ao iniciar sincronização';
      set({
        tracker: {
          ...get().tracker,
          status: 'failed',
          progress: 0,
          step: `Falha na sincronização: ${errDetail}`,
          error: errDetail,
          estimated_seconds_remaining: 0
        }
      });
      try {
        await api.post('/sync/status/abort', { error: errDetail }).catch(() => null);
      } catch {}
      throw error;
    }
  },

  // 3. Sincronização Sob Demanda (por Período)
  triggerSync: async (data_inicio: string, data_fim: string) => {
    set({
      isWidgetDismissed: false,
      tracker: {
        ...initialTracker,
        status: 'processing',
        progress: 10,
        step: `Iniciando sincronização (${data_inicio} até ${data_fim})...`,
        estimated_seconds_remaining: 45,
        periodo: { data_inicio, data_fim }
      }
    });

    try {
      await api.post('/sync', { data_inicio, data_fim });
      await get().fetchStatus();
    } catch (error: any) {
      console.error('Erro no sync por período:', error);
      const errDetail = error.response?.data?.detail || error.message || 'Falha ao iniciar sincronização';
      set({
        tracker: {
          ...get().tracker,
          status: 'failed',
          progress: 0,
          step: `Falha na sincronização: ${errDetail}`,
          error: errDetail,
          estimated_seconds_remaining: 0
        }
      });
      try {
        await api.post('/sync/status/abort', { error: errDetail }).catch(() => null);
      } catch {}
      throw error;
    }
  },

  // Compatibilidade com chamadas legado
  executeStepPipeline: async (data_inicio?: string, data_fim?: string) => {
    if (data_inicio && data_fim) {
      await get().triggerSync(data_inicio, data_fim);
    } else {
      await get().triggerIncrementalCampaignSync();
    }
  },

  // 4. Recálculo Oficial da Campanha Ativa
  triggerCampaignRecalculation: async () => {
    set({
      isWidgetDismissed: false,
      tracker: {
        ...initialTracker,
        status: 'processing',
        progress: 25,
        step: 'Iniciando apuração dos indicadores oficiais...',
        estimated_seconds_remaining: 10,
        elapsed_seconds: 0
      }
    });

    try {
      set({
        tracker: {
          ...get().tracker,
          progress: 50,
          step: 'Executando motor de cálculo analítico no PostgreSQL...'
        }
      });

      const res = await api.post('/calculo/campanha', {});

      set({
        tracker: {
          status: 'success',
          progress: 100,
          step: 'Contabilização da campanha concluída com sucesso!',
          current_table: null,
          estimated_seconds_remaining: 0,
          elapsed_seconds: 3.5,
          total_rows: res.data?.total_processado || 0,
          tables: {
            chamados: { status: 'success', rows: res.data?.total_processado || 0 },
            reincidentes: { status: 'success', rows: res.data?.total_processado || 0 },
            pecas: { status: 'success', rows: res.data?.total_processado || 0 }
          }
        }
      });
    } catch (error: any) {
      console.error('Erro ao recalcular campanha:', error);
      const errDetail = error.response?.data?.detail || error.message || 'Falha no cálculo';
      set({
        tracker: {
          ...initialTracker,
          status: 'failed',
          progress: 0,
          step: `Erro ao processar os cálculos: ${errDetail}`,
          error: errDetail
        }
      });
      throw error;
    }
  }
}));
