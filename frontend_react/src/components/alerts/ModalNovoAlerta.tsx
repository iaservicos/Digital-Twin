import React, { useState } from 'react';
import { 
  X, 
  Send, 
  Users, 
  AlertTriangle, 
  Sparkles, 
  Building2, 
  Radio, 
  Loader2,
  CheckCircle2
} from 'lucide-react';
import { useAlertStore } from '../../store/alertStore';
import { useAuthStore } from '../../store/authStore';

export const ModalNovoAlerta: React.FC = () => {
  const { isNovoAlertaOpen, closeNovoAlertaModal, criarAlerta } = useAlertStore();
  const { user } = useAuthStore();

  const userRole = (user?.role || 'PADRAO').toUpperCase();
  const isModerador = userRole === 'MODERADOR' || userRole === 'ROLE_MODERADOR' || userRole === 'GERENTE' || userRole === 'ROLE_GERENTE';

  const [titulo, setTitulo] = useState('');
  const [mensagem, setMensagem] = useState('');
  const [categoria, setCategoria] = useState<'COMUNICADO' | 'OPERACIONAL' | 'URGENTE' | 'PREMIACAO'>('COMUNICADO');
  const [publicoAlvo, setPublicoAlvo] = useState<'TODOS' | 'SUPERVISORES' | 'TECNICOS' | 'BASE'>('TODOS');
  const [alvoId, setAlvoId] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState(false);

  if (!isNovoAlertaOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!titulo.trim() || !mensagem.trim()) return;

    setSubmitting(true);
    const ok = await criarAlerta({
      titulo: titulo.trim(),
      mensagem: mensagem.trim(),
      categoria,
      publico_alvo: isModerador ? publicoAlvo : 'TECNICOS',
      alvo_id: alvoId.trim() || null
    });

    setSubmitting(false);
    if (ok) {
      setSuccess(true);
      setTimeout(() => {
        setSuccess(false);
        setTitulo('');
        setMensagem('');
        closeNovoAlertaModal();
      }, 1200);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm animate-fade-in">
      <div 
        className="w-full max-w-lg rounded-2xl bg-light-surface dark:bg-surface border border-light-border dark:border-border shadow-2xl overflow-hidden flex flex-col max-h-[90vh]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Cabeçalho */}
        <div className="px-5 py-4 border-b border-light-border dark:border-border flex items-center justify-between bg-light-surface-elevated/80 dark:bg-surface-elevated/80">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-primary/15 text-primary flex items-center justify-center">
              <Radio size={18} />
            </div>
            <div>
              <h3 className="text-sm font-black text-light-text-main dark:text-text-main">
                {isModerador ? 'Novo Alerta ou Comunicado Oficial' : 'Enviar Comunicado para Equipe'}
              </h3>
              <p className="text-[11px] text-light-text-muted dark:text-text-muted">
                Dispare comunicados em tempo real diretamente para o sino dos técnicos.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={closeNovoAlertaModal}
            className="w-7 h-7 rounded-full flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main hover:bg-light-surface dark:hover:bg-surface transition-colors cursor-pointer"
          >
            <X size={16} />
          </button>
        </div>

        {/* Formulário */}
        <form onSubmit={handleSubmit} className="p-5 space-y-4 overflow-y-auto">
          {success ? (
            <div className="py-8 flex flex-col items-center justify-center text-center space-y-2">
              <CheckCircle2 size={42} className="text-emerald-500 animate-bounce" />
              <h4 className="text-base font-bold text-light-text-main dark:text-text-main">
                Comunicado Disparado com Sucesso!
              </h4>
              <p className="text-xs text-light-text-muted dark:text-text-muted">
                Os usuários selecionados receberão a notificação no sino imediatamente.
              </p>
            </div>
          ) : (
            <>
              {/* Título */}
              <div className="space-y-1">
                <label className="text-xs font-bold text-light-text-secondary dark:text-text-secondary">
                  Título do Comunicado *
                </label>
                <input
                  type="text"
                  required
                  placeholder="Ex: Foco no SLA da Operação - Plantão de Sábado"
                  value={titulo}
                  onChange={(e) => setTitulo(e.target.value)}
                  className="w-full px-3 py-2 text-xs font-semibold rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border text-light-text-main dark:text-text-main focus:border-primary outline-none transition-all"
                />
              </div>

              {/* Categoria */}
              <div className="space-y-1.5">
                <label className="text-xs font-bold text-light-text-secondary dark:text-text-secondary">
                  Categoria de Prioridade
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  <button
                    type="button"
                    onClick={() => setCategoria('COMUNICADO')}
                    className={`py-1.5 px-2 rounded-lg text-[11px] font-bold border transition-all cursor-pointer flex items-center justify-center gap-1.5 ${
                      categoria === 'COMUNICADO'
                        ? 'bg-blue-500/15 border-blue-500/40 text-blue-500'
                        : 'bg-light-surface-elevated dark:bg-surface-elevated border-transparent text-light-text-muted dark:text-text-muted'
                    }`}
                  >
                    <Sparkles size={12} />
                    Comunicado
                  </button>

                  <button
                    type="button"
                    onClick={() => setCategoria('OPERACIONAL')}
                    className={`py-1.5 px-2 rounded-lg text-[11px] font-bold border transition-all cursor-pointer flex items-center justify-center gap-1.5 ${
                      categoria === 'OPERACIONAL'
                        ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-500'
                        : 'bg-light-surface-elevated dark:bg-surface-elevated border-transparent text-light-text-muted dark:text-text-muted'
                    }`}
                  >
                    <Building2 size={12} />
                    Operacional
                  </button>

                  <button
                    type="button"
                    onClick={() => setCategoria('URGENTE')}
                    className={`py-1.5 px-2 rounded-lg text-[11px] font-bold border transition-all cursor-pointer flex items-center justify-center gap-1.5 ${
                      categoria === 'URGENTE'
                        ? 'bg-rose-500/15 border-rose-500/40 text-rose-500'
                        : 'bg-light-surface-elevated dark:bg-surface-elevated border-transparent text-light-text-muted dark:text-text-muted'
                    }`}
                  >
                    <AlertTriangle size={12} />
                    Urgente
                  </button>

                  <button
                    type="button"
                    onClick={() => setCategoria('PREMIACAO')}
                    className={`py-1.5 px-2 rounded-lg text-[11px] font-bold border transition-all cursor-pointer flex items-center justify-center gap-1.5 ${
                      categoria === 'PREMIACAO'
                        ? 'bg-amber-500/15 border-amber-500/40 text-amber-500'
                        : 'bg-light-surface-elevated dark:bg-surface-elevated border-transparent text-light-text-muted dark:text-text-muted'
                    }`}
                  >
                    <Sparkles size={12} />
                    Premiação
                  </button>
                </div>
              </div>

              {/* Público Alvo (Apenas Moderadores podem escolher todos os níveis) */}
              {isModerador ? (
                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-light-text-secondary dark:text-text-secondary flex items-center gap-1">
                    <Users size={12} className="text-primary" />
                    Destinatários (Público-Alvo)
                  </label>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                    <button
                      type="button"
                      onClick={() => setPublicoAlvo('TODOS')}
                      className={`py-1.5 px-2 rounded-lg text-[11px] font-bold border transition-all cursor-pointer text-center ${
                        publicoAlvo === 'TODOS'
                          ? 'bg-primary/15 border-primary text-primary'
                          : 'bg-light-surface-elevated dark:bg-surface-elevated border-transparent text-light-text-muted dark:text-text-muted'
                      }`}
                    >
                      Todos
                    </button>

                    <button
                      type="button"
                      onClick={() => setPublicoAlvo('SUPERVISORES')}
                      className={`py-1.5 px-2 rounded-lg text-[11px] font-bold border transition-all cursor-pointer text-center ${
                        publicoAlvo === 'SUPERVISORES'
                          ? 'bg-primary/15 border-primary text-primary'
                          : 'bg-light-surface-elevated dark:bg-surface-elevated border-transparent text-light-text-muted dark:text-text-muted'
                      }`}
                    >
                      Supervisores
                    </button>

                    <button
                      type="button"
                      onClick={() => setPublicoAlvo('TECNICOS')}
                      className={`py-1.5 px-2 rounded-lg text-[11px] font-bold border transition-all cursor-pointer text-center ${
                        publicoAlvo === 'TECNICOS'
                          ? 'bg-primary/15 border-primary text-primary'
                          : 'bg-light-surface-elevated dark:bg-surface-elevated border-transparent text-light-text-muted dark:text-text-muted'
                      }`}
                    >
                      Técnicos
                    </button>

                    <button
                      type="button"
                      onClick={() => setPublicoAlvo('BASE')}
                      className={`py-1.5 px-2 rounded-lg text-[11px] font-bold border transition-all cursor-pointer text-center ${
                        publicoAlvo === 'BASE'
                          ? 'bg-primary/15 border-primary text-primary'
                          : 'bg-light-surface-elevated dark:bg-surface-elevated border-transparent text-light-text-muted dark:text-text-muted'
                      }`}
                    >
                      Por Base ATP
                    </button>
                  </div>

                  {publicoAlvo === 'BASE' && (
                    <div className="mt-2">
                      <input
                        type="text"
                        placeholder="Informe o Código ou Nome da Base (ex: SP-CENTRO, ATP01)"
                        value={alvoId}
                        onChange={(e) => setAlvoId(e.target.value)}
                        className="w-full px-3 py-1.5 text-xs rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border text-light-text-main dark:text-text-main focus:border-primary outline-none"
                      />
                    </div>
                  )}
                </div>
              ) : (
                <div className="p-2.5 rounded-xl bg-primary/10 border border-primary/20 text-[11px] text-primary flex items-center gap-2">
                  <Users size={14} className="shrink-0" />
                  <span>Este comunicado será entregue a <strong>todos os técnicos da sua equipe</strong>.</span>
                </div>
              )}

              {/* Mensagem */}
              <div className="space-y-1">
                <label className="text-xs font-bold text-light-text-secondary dark:text-text-secondary">
                  Mensagem Detalhada *
                </label>
                <textarea
                  rows={4}
                  required
                  placeholder="Escreva a mensagem ou orientação para o grupo selecionado..."
                  value={mensagem}
                  onChange={(e) => setMensagem(e.target.value)}
                  className="w-full px-3 py-2 text-xs font-medium rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border text-light-text-main dark:text-text-main focus:border-primary outline-none transition-all resize-none"
                />
              </div>

              {/* Rodapé e Botão de Envio */}
              <div className="pt-2 flex items-center justify-end gap-2 border-t border-light-border dark:border-border">
                <button
                  type="button"
                  onClick={closeNovoAlertaModal}
                  className="px-4 py-2 rounded-xl text-xs font-semibold text-light-text-muted dark:text-text-muted hover:bg-light-surface-elevated dark:hover:bg-surface-elevated transition-colors cursor-pointer"
                >
                  Cancelar
                </button>

                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 rounded-xl text-xs font-bold bg-primary text-background hover:opacity-90 flex items-center gap-2 transition-all cursor-pointer shadow-sm disabled:opacity-50"
                >
                  {submitting ? (
                    <>
                      <Loader2 size={14} className="animate-spin" />
                      <span>Disparando...</span>
                    </>
                  ) : (
                    <>
                      <Send size={14} />
                      <span>Enviar Alerta</span>
                    </>
                  )}
                </button>
              </div>
            </>
          )}
        </form>
      </div>
    </div>
  );
};

export default ModalNovoAlerta;

