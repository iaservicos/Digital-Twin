import React, { useState, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore, getDefaultRouteForUser } from '../store/authStore';
import { useThemeStore } from '../store/themeStore';
import { api } from '../services/api';
import { getBrilhaLogoFallbackSrc, getBrilhaLogoSrc, isChristmasSeason } from '../utils/brandLogo';
import { asset } from '../utils/caminhos';
import { 
  Target, 
  Trophy, 
  ArrowRight, 
  Lock, 
  Eye, 
  EyeOff, 
  ShieldCheck, 
  CheckCircle2, 
  Sparkles, 
  Award,
  ChevronLeft,
  Sun,
  Moon
} from 'lucide-react';
import { validatePassword, SENHA_PADRAO_SISTEMA } from '../utils/passwordValidator';
import { toTitleCase } from '../utils/stringFormatters';
import MatrixBackground from '../components/common/MatrixBackground';
import { ScoringRulesSlides, RuleSlideIndex } from '../components/onboarding/ScoringRulesSlides';

export default function OnboardingScreen() {
  const navigate = useNavigate();
  const { user, updateUser, logout } = useAuthStore();
  const { theme, setTheme } = useThemeStore();
  const natalAtivo = isChristmasSeason();
  const [step, setStep] = useState(0);
  const isDarkTheme =
    theme === 'dark' ||
    (theme === 'system' &&
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-color-scheme: dark)').matches);

  // States para redefinição de senha
  const [novaSenha, setNovaSenha] = useState('');
  const [confirmaSenha, setConfirmaSenha] = useState('');
  const [showNovaSenha, setShowNovaSenha] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Validação em tempo real com as regras de complexidade
  const passwordValidation = useMemo(() => validatePassword(novaSenha), [novaSenha]);
  const isDifferentFromDefault = Boolean(
    novaSenha &&
    (!SENHA_PADRAO_SISTEMA || novaSenha.toLowerCase() !== SENHA_PADRAO_SISTEMA.toLowerCase())
  );
  const isMatching = Boolean(novaSenha && confirmaSenha && novaSenha === confirmaSenha);
  const isFormValid = passwordValidation.isValid && isDifferentFromDefault && isMatching;

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!passwordValidation.isValid) {
      setError(passwordValidation.errors[0] || 'A nova senha não atende aos requisitos mínimos.');
      return;
    }

    if (!isDifferentFromDefault) {
      setError('Por segurança, sua nova senha não pode ser igual à senha provisória inicial.');
      return;
    }

    if (!isMatching) {
      setError('As senhas digitadas não coincidem.');
      return;
    }

    try {
      setLoading(true);
      await api.post('/auth/change-password', {
        matricula: user?.matricula,
        novaSenha: novaSenha
      });

      setLoading(false);
      setStep(2); // Avança para o passo explicativo de pontuação e regras
    } catch (err: any) {
      setLoading(false);
      setError(err.response?.data?.detail || err.response?.data?.message || 'Erro ao alterar a senha. Tente novamente.');
    }
  };

  const handleFinish = async () => {
    try {
      // Conclui o primeiro acesso atualizando o perfil local
      await updateUser({ primeiroAcesso: false });
    } catch (err) {
      console.error('Erro ao atualizar primeiro acesso:', err);
    }

    navigate(getDefaultRouteForUser(user), { replace: true });
  };

  const stepsLabels = [
    'Boas-Vindas',
    'Segurança',
    'Premiação',
    'Pontuação',
    'SLA',
    'Reincidência',
    'Peças',
    'Perdas',
    'Tudo Pronto'
  ];

  const mainCardClass =
    'bg-white/95 dark:glass-bento border border-light-borderStrong dark:border-primary/30 rounded-3xl p-6 sm:p-10 shadow-[0_20px_50px_rgba(28,25,23,0.08)] dark:shadow-2xl relative overflow-hidden animate-in zoom-in-95 duration-300';
  const subCardClass =
    'bg-light-surface dark:bg-white/5 border border-light-borderStrong dark:border-white/5 rounded-2xl';
  const primaryCtaClass =
    'bg-[#2E6367] hover:bg-[#245256] dark:bg-primary dark:hover:brightness-110 text-white dark:text-slate-950 font-bold active:scale-[0.98] transition-all shadow-lg shadow-primary/20 cursor-pointer uppercase tracking-wider';

  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-light-background dark:bg-background text-light-text-main dark:text-text-main p-4 sm:p-6 overflow-x-hidden relative font-sans transition-colors">
      {/* Alternância rápida Claro / Escuro no Onboarding */}
      <button
        type="button"
        onClick={() => setTheme(isDarkTheme ? 'light' : 'dark')}
        className="self-end mb-3 sm:mb-0 sm:fixed sm:top-4 sm:right-4 z-20 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold bg-white/90 dark:bg-surface/90 text-light-text-main dark:text-text-main border border-light-borderStrong dark:border-white/10 shadow-sm hover:border-primary transition-colors cursor-pointer shrink-0"
        title={isDarkTheme ? 'Alternar para Modo Claro' : 'Alternar para Modo Escuro'}
      >
        {isDarkTheme ? <Sun size={14} className="text-amber-400" /> : <Moon size={14} className="text-[#2E6367]" />}
        <span>{isDarkTheme ? 'Claro' : 'Escuro'}</span>
      </button>

      {/* Fundo Procedural (Chuva Natalina em dezembro; Matrix Cyber nos demais meses) adaptado ao tema */}
      <MatrixBackground
        respectTheme
        opacity={isDarkTheme ? (natalAtivo ? 0.12 : 0.15) : (natalAtivo ? 0.52 : 0.25)}
        fontSize={natalAtivo ? 13 : 11}
      />

      {/* Glows de ambientação nas extremidades */}
      <div className="absolute top-[-10%] left-[-10%] w-96 h-96 bg-primary/10 dark:bg-primary/20 rounded-full blur-[120px] pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-96 h-96 bg-primary/10 dark:bg-primary/15 rounded-full blur-[120px] pointer-events-none" />

      {/* Container Central */}
      <div className="max-w-2xl w-full z-10 animate-in fade-in slide-in-from-bottom-6 duration-500 my-auto">
        
        {/* Barra de Progresso Superior */}
        <div className="mb-6 flex flex-col gap-2">
          <div className="flex justify-between items-center px-1 text-xs font-semibold text-light-text-secondary dark:text-text-muted uppercase tracking-wider">
            <span>Passo {step + 1} de {stepsLabels.length}</span>
            <span className="text-[#2E6367] dark:text-primary font-bold">{stepsLabels[step]}</span>
          </div>
          <div className="grid grid-cols-9 gap-1 sm:gap-2">
            {stepsLabels.map((label, idx) => (
              <div 
                key={label}
                className={`h-1.5 rounded-full transition-all duration-300 ${
                  idx <= step ? 'bg-[#2E6367] dark:bg-primary shadow-sm shadow-primary/30' : 'bg-light-borderStrong dark:bg-white/10'
                }`}
              />
            ))}
          </div>
        </div>

        {/* ============================================================== */}
        {/* PASSO 0: BOAS-VINDAS AO BRILHA+ */}
        {/* ============================================================== */}
        {step === 0 && (
          <div className={`${mainCardClass} text-center`}>
            {/* Glow interno decorativo */}
            <div className="absolute -top-16 -right-16 w-48 h-48 bg-primary/10 dark:bg-primary/15 rounded-full blur-3xl pointer-events-none" />

            <div className="mx-auto flex items-center justify-center gap-3 mb-6">
              <img 
                src={asset('Logo/positivo_tecnologia.png')} 
                alt="Positivo Tecnologia" 
                className="h-9 w-auto object-contain dark:brightness-100 brightness-0 opacity-90"
              />
            </div>

            <div className="flex justify-center mb-4">
              <img
                src={getBrilhaLogoSrc(theme)}
                alt="Brilha+ Logo"
                className="w-48 sm:w-64 h-auto object-contain dark:drop-shadow-glow-primary"
                onError={(e) => {
                  e.currentTarget.onerror = null;
                  e.currentTarget.src = getBrilhaLogoFallbackSrc(theme, true);
                }}
              />
            </div>

            <h1 className="text-2xl sm:text-3xl font-black text-light-text-main dark:text-text-main mb-3">
              Bem-vindo(a) ao <span className="text-[#2E6367] dark:text-primary">Brilha+</span>!
            </h1>

            <p className="text-sm sm:text-base text-light-text-secondary dark:text-text-muted mb-6 leading-relaxed max-w-lg mx-auto">
              Olá, <strong className="text-light-text-main dark:text-text-main">{user?.nomeCompleto ? toTitleCase(user.nomeCompleto) : (user?.matricula || 'Colaborador')}</strong>! 
              Este é o seu portal oficial de performance, metas e reconhecimento da Positivo.
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-8 text-left">
              <div className={`${subCardClass} p-3.5 flex flex-col gap-1.5`}>
                <div className="w-8 h-8 rounded-lg bg-primary/15 flex items-center justify-center text-[#2E6367] dark:text-primary">
                  <Target size={18} />
                </div>
                <h2 className="text-xs font-bold text-light-text-main dark:text-text-main">Metas em Tempo Real</h2>
                <p className="text-[11px] text-light-text-secondary dark:text-text-muted leading-snug">
                  Acompanhe seus indicadores de SLA e Reincidência dia a dia.
                </p>
              </div>

              <div className={`${subCardClass} p-3.5 flex flex-col gap-1.5`}>
                <div className="w-8 h-8 rounded-lg bg-primary/15 flex items-center justify-center text-[#2E6367] dark:text-primary">
                  <Award size={18} />
                </div>
                <h2 className="text-xs font-bold text-light-text-main dark:text-text-main">Premiações Mensais</h2>
                <p className="text-[11px] text-light-text-secondary dark:text-text-muted leading-snug">
                  Bata as metas operacionais e conquiste premiações exclusivas.
                </p>
              </div>

              <div className={`${subCardClass} p-3.5 flex flex-col gap-1.5`}>
                <div className="w-8 h-8 rounded-lg bg-primary/15 flex items-center justify-center text-[#2E6367] dark:text-primary">
                  <Sparkles size={18} />
                </div>
                <h2 className="text-xs font-bold text-light-text-main dark:text-text-main">Transparência Total</h2>
                <p className="text-[11px] text-light-text-secondary dark:text-text-muted leading-snug">
                  Histórico completo de chamados e critérios de cálculo abertos.
                </p>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
              <button
                type="button"
                onClick={() => setStep(1)}
                className={`w-full sm:w-auto px-8 py-3.5 rounded-xl text-sm flex items-center justify-center gap-2 ${primaryCtaClass}`}
              >
                <span>Iniciar Primeiro Acesso</span>
                <ArrowRight size={18} />
              </button>
            </div>
          </div>
        )}

        {/* ============================================================== */}
        {/* PASSO 1: SEGURANÇA EM 1º LUGAR (NOVA SENHA PESSOAL) */}
        {/* ============================================================== */}
        {step === 1 && (
          <div className={mainCardClass}>
            <div className="flex items-center gap-2 mb-6 text-light-text-secondary dark:text-text-muted">
              <button
                type="button"
                onClick={() => setStep(0)}
                className="hover:text-light-text-main dark:hover:text-text-main flex items-center gap-1 text-xs font-semibold cursor-pointer transition-colors"
              >
                <ChevronLeft size={16} /> Voltar
              </button>
            </div>

            <div className="flex flex-col items-center text-center mb-6">
              <div className="w-14 h-14 rounded-2xl bg-primary/15 border border-primary/30 flex items-center justify-center text-[#2E6367] dark:text-primary mb-3 shadow-inner">
                <ShieldCheck size={28} />
              </div>
              <h2 className="text-xl sm:text-2xl font-bold text-light-text-main dark:text-text-main">
                Segurança em 1º Lugar
              </h2>
              <p className="text-xs sm:text-sm text-light-text-secondary dark:text-text-muted mt-1 max-w-md leading-relaxed">
                Como este é o seu primeiro acesso ao Brilha+, cadastre sua nova senha pessoal e intransferível antes de continuar.
              </p>
            </div>

            {error && (
              <div className="bg-rose-500/10 border border-rose-500/40 text-rose-700 dark:text-red-300 p-3.5 rounded-xl text-xs font-semibold text-center mb-5">
                {error}
              </div>
            )}

            <form onSubmit={handlePasswordChange} className="space-y-4 max-w-md mx-auto">
              <div className="space-y-1">
                <label className="text-[0.6875rem] font-bold text-light-text-secondary dark:text-text-muted uppercase tracking-wider pl-1">
                  Nova Senha Pessoal
                </label>
                <div className="relative">
                  <Lock size={16} className="absolute left-4 top-1/2 -translate-y-1/2 text-light-text-secondary dark:text-text-muted pointer-events-none" />
                  <input
                    type={showNovaSenha ? "text" : "password"}
                    required
                    minLength={8}
                    value={novaSenha}
                    onChange={(e) => setNovaSenha(e.target.value)}
                    placeholder="Mínimo 8 caracteres"
                    autoComplete="new-password"
                    className="w-full bg-white dark:glass-bento border border-light-borderStrong dark:border-white/10 text-light-text-main dark:text-text-main rounded-xl pl-10 pr-10 py-3 text-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/40 transition-all placeholder:text-light-text-muted/70 dark:placeholder:text-text-muted/60 shadow-inner"
                  />
                  <button
                    type="button"
                    onClick={() => setShowNovaSenha(!showNovaSenha)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-light-text-secondary dark:text-text-muted hover:text-[#2E6367] dark:hover:text-primary transition-colors cursor-pointer"
                  >
                    {showNovaSenha ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>

              <div className="space-y-1">
                <label className="text-[0.6875rem] font-bold text-light-text-secondary dark:text-text-muted uppercase tracking-wider pl-1">
                  Confirmação da Nova Senha
                </label>
                <div className="relative">
                  <Lock size={16} className="absolute left-4 top-1/2 -translate-y-1/2 text-light-text-secondary dark:text-text-muted pointer-events-none" />
                  <input
                    type={showNovaSenha ? "text" : "password"}
                    required
                    minLength={8}
                    value={confirmaSenha}
                    onChange={(e) => setConfirmaSenha(e.target.value)}
                    placeholder="Repita a nova senha"
                    autoComplete="new-password"
                    className="w-full bg-white dark:glass-bento border border-light-borderStrong dark:border-white/10 text-light-text-main dark:text-text-main rounded-xl pl-10 pr-4 py-3 text-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/40 transition-all placeholder:text-light-text-muted/70 dark:placeholder:text-text-muted/60 shadow-inner"
                  />
                </div>
              </div>

              {/* Checklist de Validação Dinâmica */}
              <div className="bg-light-surface dark:bg-white/5 rounded-xl p-3.5 border border-light-borderStrong dark:border-white/5 text-[0.6875rem] space-y-1.5 text-light-text-secondary dark:text-text-muted">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                  <div className={`flex items-center gap-1.5 ${passwordValidation.hasMinLength ? 'text-emerald-700 dark:text-emerald-400 font-semibold' : ''}`}>
                    <CheckCircle2 size={13} className={passwordValidation.hasMinLength ? 'text-emerald-700 dark:text-emerald-400' : 'opacity-45'} />
                    <span>Pelo menos 8 caracteres</span>
                  </div>
                  <div className={`flex items-center gap-1.5 ${passwordValidation.hasUpperCase ? 'text-emerald-700 dark:text-emerald-400 font-semibold' : ''}`}>
                    <CheckCircle2 size={13} className={passwordValidation.hasUpperCase ? 'text-emerald-700 dark:text-emerald-400' : 'opacity-45'} />
                    <span>Letra maiúscula (A-Z)</span>
                  </div>
                  <div className={`flex items-center gap-1.5 ${passwordValidation.hasLowerCase ? 'text-emerald-700 dark:text-emerald-400 font-semibold' : ''}`}>
                    <CheckCircle2 size={13} className={passwordValidation.hasLowerCase ? 'text-emerald-700 dark:text-emerald-400' : 'opacity-45'} />
                    <span>Letra minúscula (a-z)</span>
                  </div>
                  <div className={`flex items-center gap-1.5 ${passwordValidation.hasNumber ? 'text-emerald-700 dark:text-emerald-400 font-semibold' : ''}`}>
                    <CheckCircle2 size={13} className={passwordValidation.hasNumber ? 'text-emerald-700 dark:text-emerald-400' : 'opacity-45'} />
                    <span>Número (0-9)</span>
                  </div>
                  <div className={`flex items-center gap-1.5 ${passwordValidation.hasSpecialChar ? 'text-emerald-700 dark:text-emerald-400 font-semibold' : ''}`}>
                    <CheckCircle2 size={13} className={passwordValidation.hasSpecialChar ? 'text-emerald-700 dark:text-emerald-400' : 'opacity-45'} />
                    <span>Caractere especial (!@#$...)</span>
                  </div>
                  <div className={`flex items-center gap-1.5 ${isDifferentFromDefault ? 'text-emerald-700 dark:text-emerald-400 font-semibold' : ''}`}>
                    <CheckCircle2 size={13} className={isDifferentFromDefault ? 'text-emerald-700 dark:text-emerald-400' : 'opacity-45'} />
                    <span>Diferente da provisória</span>
                  </div>
                </div>
                <div className={`flex items-center gap-1.5 pt-1.5 border-t border-light-borderStrong/70 dark:border-white/5 ${isMatching ? 'text-emerald-700 dark:text-emerald-400 font-semibold' : ''}`}>
                  <CheckCircle2 size={13} className={isMatching ? 'text-emerald-700 dark:text-emerald-400' : 'opacity-45'} />
                  <span>Senhas idênticas</span>
                </div>
              </div>

              <div className="pt-2">
                <button
                  type="submit"
                  disabled={loading || !isFormValid}
                  className={`w-full flex items-center justify-center py-3.5 px-6 rounded-xl text-sm disabled:opacity-50 disabled:cursor-not-allowed ${primaryCtaClass}`}
                >
                  {loading ? 'Salvando...' : 'Salvar Nova Senha & Continuar'}
                </button>
              </div>
            </form>
          </div>
        )}

        {/* ============================================================== */}
        {/* PASSOS 2 A 7: REGRAS DE PREMIAÇÃO E PONTUAÇÃO (6 TELAS) */}
        {/* ============================================================== */}
        {step >= 2 && step <= 7 && (
          <ScoringRulesSlides
            slideIndex={(step - 2) as RuleSlideIndex}
            onBack={() => setStep((prev) => Math.max(1, prev - 1))}
            onNext={() => setStep((prev) => Math.min(8, prev + 1))}
            mainCardClass={mainCardClass}
            subCardClass={subCardClass}
            primaryCtaClass={primaryCtaClass}
          />
        )}

        {/* ============================================================== */}
        {/* PASSO 8: TUDO PRONTO! (CONCLUSÃO E ACESSO AO DASHBOARD) */}
        {/* ============================================================== */}
        {step === 8 && (
          <div className={`${mainCardClass} sm:p-12 text-center`}>
            <div className="flex items-center mb-4">
              <button
                type="button"
                onClick={() => setStep(7)}
                className="text-light-text-secondary dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main flex items-center gap-1 text-xs font-semibold cursor-pointer transition-colors"
              >
                <ChevronLeft size={16} /> Voltar
              </button>
            </div>
            {/* Glow comemorativo de fundo */}
            <div className="absolute -top-20 -right-20 w-56 h-56 bg-primary/10 dark:bg-primary/20 rounded-full blur-3xl pointer-events-none" />
            <div className="absolute -bottom-20 -left-20 w-56 h-56 bg-amber-500/10 dark:bg-amber-500/15 rounded-full blur-3xl pointer-events-none" />

            <div className="mx-auto w-20 h-20 rounded-3xl bg-primary/15 border border-primary/30 flex items-center justify-center text-[#2E6367] dark:text-primary mb-6 shadow-md dark:shadow-[0_0_35px_rgba(95,149,152,0.3)] animate-pulse">
              <Trophy size={42} />
            </div>

            <h2 className="text-2xl sm:text-3xl font-black text-light-text-main dark:text-text-main mb-3">
              Tudo Pronto para Brilhar!
            </h2>

            <p className="text-sm sm:text-base text-light-text-secondary dark:text-text-muted mb-8 max-w-md mx-auto leading-relaxed">
              Sua nova senha foi salva com segurança e você já conhece os critérios de apuração.
              Agora, acompanhe seus números e busque o topo do ranking!
            </p>

            <button
              type="button"
              onClick={handleFinish}
              className={`w-full sm:w-auto px-10 py-4 rounded-xl font-black text-sm sm:text-base flex items-center justify-center gap-2 mx-auto ${primaryCtaClass}`}
            >
              <span>Acessar Meu Painel</span>
              <ArrowRight size={20} />
            </button>
          </div>
        )}

      </div>

      {/* Rodapé discreto com opção de Sair */}
      <div className="mt-6 z-10 text-center">
        <button
          type="button"
          onClick={logout}
          className="text-xs font-medium text-light-text-secondary dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main transition-colors cursor-pointer"
        >
          Deseja entrar com outra conta? <span className="underline">Sair</span>
        </button>
      </div>
    </div>
  );
}
