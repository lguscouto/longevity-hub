import React, { useContext, useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Dumbbell,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Moon,
  ShieldAlert,
  ShieldCheck,
  Sun,
  User,
} from 'lucide-react'
import App from '../App'
import { ThemeContext } from '../context/ThemeContext'
import { requestJson } from '../lib/api'
import { LoginBackgroundAnimation } from './LoginBackgroundAnimation'
import { Button, FormField, IconButton, Input, LoadingIndicator } from './ui'

function isTrainerRoute() {
  return /^#(?:personal|trainer|treinador|personal-trainer)(?:$|[?&#/])/i.test(window.location.hash)
}

export function OwnerAccess() {
  const themeCtx = useContext(ThemeContext)
  const theme = themeCtx?.theme ?? 'dark'
  const toggleTheme = themeCtx?.toggleTheme ?? (() => {})

  const [trainerRoute, setTrainerRoute] = useState(isTrainerRoute)
  const [authenticated, setAuthenticated] = useState(false)
  const [publicUrl, setPublicUrl] = useState<string | null>(null)
  const [checking, setChecking] = useState(true)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const change = () => setTrainerRoute(isTrainerRoute())
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])

  useEffect(() => {
    if (!authenticated) return
    let active = true
    const verify = () => {
      requestJson('/api/owner/session').catch(() => {
        if (active) setAuthenticated(false)
      })
    }
    const timer = window.setInterval(verify, 60_000)
    const visibility = () => { if (document.visibilityState === 'visible') verify() }
    document.addEventListener('visibilitychange', visibility)
    return () => { active = false; window.clearInterval(timer); document.removeEventListener('visibilitychange', visibility) }
  }, [authenticated])

  useEffect(() => {
    let active = true
    requestJson<{ authenticated: boolean; public_url?: string | null }>('/api/owner/session').then((res) => {
      if (active) {
        setPublicUrl(res?.public_url ?? null)
        setAuthenticated(true)
      }
    }).catch(() => {}).finally(() => {
      if (active) setChecking(false)
    })
    return () => { active = false }
  }, [])

  async function login(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const res = await requestJson<{ authenticated: boolean; public_url?: string | null }>('/api/owner/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: username.trim(), password }),
      })
      setPassword('')
      setShowPassword(false)
      setPublicUrl(res?.public_url ?? null)
      setAuthenticated(true)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Não foi possível entrar.')
    } finally { setBusy(false) }
  }

  async function logout() {
    try { await requestJson('/api/owner/logout', { method: 'POST' }) } finally {
      setAuthenticated(false)
      setPublicUrl(null)
      window.location.hash = ''
    }
  }

  const localHost = ['localhost', '127.0.0.1', '[::1]', '::1'].includes(window.location.hostname)
  const localAccess = localHost && window.location.protocol === 'http:'
  const httpsAccess = window.location.protocol === 'https:'

  if (checking) {
    return (
      <div className="min-h-screen flex flex-col bg-slate-50 dark:bg-longevity-bg text-slate-900 dark:text-slate-100 font-sans">
        <main className="flex-1 flex items-center justify-center p-6">
          <div className="glass-panel px-6 py-4 rounded-radius-xl border border-slate-200 dark:border-slate-800 shadow-card">
            <LoadingIndicator label="Verificando acesso…" size="md" />
          </div>
        </main>
      </div>
    )
  }

  if (trainerRoute && !authenticated) return <App publicUrl={publicUrl} />
  if (authenticated) return <App onOwnerLogout={logout} publicUrl={publicUrl} />

  return (
    <div className="relative min-h-screen flex flex-col bg-slate-50 dark:bg-longevity-bg text-slate-900 dark:text-slate-100 font-sans overflow-x-hidden">
      <LoginBackgroundAnimation />

      {/* Barra superior alinhada ao Portal do Personal e ao Header principal */}
      <header className="sticky top-0 z-sticky glass-panel border-b border-slate-200/80 dark:border-slate-800 px-3 sm:px-6 py-2.5 sm:py-3">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-2.5 sm:gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            {/* ds-exception: DSX-018 */}
            <div className="h-9 w-9 sm:h-10 sm:w-10 rounded-radius-lg bg-gradient-to-tr from-emerald-500 to-cyan-500 flex items-center justify-center text-white shrink-0 shadow-subtle">
              <Activity className="h-4 w-4 sm:h-5 sm:w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              {/* ds-exception: DSX-019 */}
              <div className="text-sm sm:text-base font-bold tracking-tight bg-gradient-to-r from-slate-900 via-slate-700 to-emerald-600 dark:from-white dark:via-slate-200 dark:to-emerald-400 bg-clip-text text-transparent flex items-center gap-2">
                <span>LONGEVIDADE</span>
                <span className="text-xs font-semibold px-2 py-0.5 rounded-radius-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border border-emerald-500/20 shrink-0">
                  HUB
                </span>
              </div>
              <div className="hidden sm:flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-400 font-medium truncate">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400 shrink-0" aria-hidden="true" />
                <span className="truncate">Gestão pessoal de saúde e longevidade • Acesso protegido</span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <IconButton
              icon={theme === 'dark' ? Sun : Moon}
              variant="ghost"
              size="md"
              onClick={toggleTheme}
              aria-label={theme === 'dark' ? 'Alternar para tema claro' : 'Alternar para tema escuro'}
              title={theme === 'dark' ? 'Alternar para tema claro' : 'Alternar para tema escuro'}
              className={theme === 'dark' ? 'text-amber-400 hover:text-amber-300' : 'text-slate-600 hover:text-slate-900'}
            />

            <a
              href="#personal"
              className="inline-flex items-center gap-1.5 px-3 py-2 min-h-[40px] rounded-radius-md border border-cyan-500/30 bg-cyan-500/5 hover:bg-cyan-500/10 text-xs font-semibold text-cyan-700 dark:text-cyan-300 transition-colors shrink-0 whitespace-nowrap focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:outline-none"
            >
              <Dumbbell className="h-4 w-4 text-cyan-600 dark:text-cyan-400 shrink-0" aria-hidden="true" />
              <span>Portal do Personal</span>
            </a>
          </div>
        </div>
      </header>

      {/* Área central com card de autenticação */}
      <main className="relative z-10 flex-1 flex flex-col items-center justify-center p-4 sm:p-6 animate-fadeIn">
        <div className="w-full max-w-md">
          <div className="glass-panel p-6 sm:p-8 rounded-radius-xl border border-slate-200 dark:border-slate-800 shadow-dialog relative overflow-hidden">
            {/* ds-exception: DSX-020 */}
            <div
              className="absolute top-0 left-1/2 -translate-x-1/2 w-48 h-1.5 bg-gradient-to-r from-emerald-500 to-cyan-400 rounded-radius-full"
              aria-hidden="true"
            />

            {/* Cabeçalho do Card */}
            <div className="flex flex-col items-center text-center mb-6">
              {/* ds-exception: DSX-021 */}
              <div className="h-14 w-14 rounded-radius-lg bg-gradient-to-tr from-emerald-600 to-cyan-500 flex items-center justify-center text-white shadow-card mb-4 ring-4 ring-emerald-500/10">
                <Activity className="h-7 w-7" aria-hidden="true" />
              </div>

              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-radius-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-700 dark:text-emerald-400 text-xs font-bold tracking-wider uppercase mb-2.5">
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Painel do Proprietário</span>
              </div>

              <h1 className="text-xl sm:text-2xl font-bold text-slate-900 dark:text-white tracking-tight">
                Acesso ao Longevidade Hub
              </h1>
              <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-400 mt-1.5 max-w-xs">
                Entre com seu usuário e sua senha para abrir o painel.
              </p>
            </div>

            {/* Alerta de Erro */}
            {error && (
              <div
                role="alert"
                className="mb-5 p-3.5 rounded-radius-md border border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300 text-xs flex items-start gap-2.5"
              >
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
                <div className="leading-relaxed">{error}</div>
              </div>
            )}

            {/* Formulário */}
            <form onSubmit={login} className="space-y-4">
              <FormField id="owner-username" label="Usuário">
                <Input
                  id="owner-username"
                  required
                  autoComplete="username"
                  autoCapitalize="none"
                  autoFocus
                  maxLength={64}
                  placeholder="Digite seu usuário"
                  leftIcon={<User className="h-4 w-4" aria-hidden="true" />}
                  value={username}
                  onChange={e => {
                    setUsername(e.target.value)
                    if (error) setError('')
                  }}
                  disabled={busy}
                />
              </FormField>

              <FormField
                id="owner-password"
                label="Senha"
                helperText={localAccess
                  ? 'Para entrar com PIN, use os 4 dígitos cadastrados.'
                  : 'Use a senha de acesso remoto. O PIN funciona apenas no computador servidor.'}
              >
                <div className="relative">
                  <Input
                    id="owner-password"
                    type={showPassword ? 'text' : 'password'}
                    required
                    autoComplete="current-password"
                    aria-describedby="owner-password-helper"
                    placeholder="••••••••"
                    leftIcon={<Lock className="h-4 w-4" aria-hidden="true" />}
                    className="pr-11"
                    value={password}
                    onChange={e => {
                      setPassword(e.target.value)
                      if (error) setError('')
                    }}
                    disabled={busy}
                  />
                  <div className="absolute right-1.5 top-1/2 -translate-y-1/2 z-10">
                    <IconButton
                      icon={showPassword ? EyeOff : Eye}
                      variant="ghost"
                      size="sm"
                      onClick={() => setShowPassword(prev => !prev)}
                      aria-label={showPassword ? 'Ocultar senha' : 'Exibir senha'}
                      title={showPassword ? 'Ocultar senha' : 'Exibir senha'}
                      disabled={busy}
                    />
                  </div>
                </div>
              </FormField>

              <Button
                disabled={busy}
                loading={busy}
                loadingText="Entrando…"
                variant="primary"
                size="lg"
                rightIcon={ArrowRight}
                type="submit"
                className="w-full justify-center shadow-card mt-2"
              >
                Entrar
              </Button>
            </form>

            {/* Rodapé informativo de segurança do card */}
            <div className="mt-6 pt-5 border-t border-slate-200/80 dark:border-slate-800/80 text-center">
              <div className="flex items-center justify-center gap-1.5 text-xs text-slate-600 dark:text-slate-400">
                {localAccess ? (
                  <>
                    <KeyRound className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400 shrink-0" aria-hidden="true" />
                    <span>Acesso local • Senha ou PIN de 4 dígitos habilitado</span>
                  </>
                ) : httpsAccess ? (
                  <>
                    <ShieldCheck className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400 shrink-0" aria-hidden="true" />
                    <span>Conexão HTTPS protegida • Acesso com senha forte</span>
                  </>
                ) : (
                  <>
                    <ShieldAlert className="h-3.5 w-3.5 text-amber-600 dark:text-amber-400 shrink-0" aria-hidden="true" />
                    <span>Conexão HTTP remota • Use senha forte e rede confiável</span>
                  </>
                )}
              </div>
            </div>
          </div>

          {/* Atalho secundário abaixo do card */}
          <div className="mt-4 text-center">
            <a
              href="#personal"
              className="inline-flex items-center justify-center gap-2 text-xs font-semibold text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100 transition-colors py-2 px-4 min-h-[40px] rounded-radius-md hover:bg-slate-200/60 dark:hover:bg-slate-800/60 focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:outline-none"
            >
              <Dumbbell className="h-3.5 w-3.5 text-cyan-600 dark:text-cyan-400 shrink-0" aria-hidden="true" />
              <span>Acessar o portal do personal</span>
              <ArrowRight className="h-3.5 w-3.5 text-slate-400 shrink-0" aria-hidden="true" />
            </a>
          </div>
        </div>
      </main>

      {/* Rodapé global consistente com o aplicativo */}
      <footer className="relative z-10 border-t border-slate-200 dark:border-slate-800/80 bg-slate-50/85 dark:bg-longevity-bg/85 py-6 px-4 sm:px-6 lg:px-8 text-xs text-slate-500 dark:text-slate-400">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2">
            <span className="font-semibold text-slate-700 dark:text-slate-300">Longevidade Hub</span>
            <span>v2.5.0</span>
            <span className="text-slate-400 dark:text-slate-600" aria-hidden="true">•</span>
            <span>Armazenamento local e privacidade de dados</span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-2xl text-center sm:text-right">
            Aviso Clínico: Este aplicativo organiza e analisa dados de saúde coletados pelo próprio usuário. Não substitui o diagnóstico, acompanhamento ou prescrição médica.
          </p>
        </div>
      </footer>
    </div>
  )
}
