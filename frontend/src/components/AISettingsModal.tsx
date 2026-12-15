import React, { useEffect, useId, useState } from 'react'
import {
  Sparkles,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  Moon,
  Sun,
  Dumbbell,
  Activity,
  Key,
  ExternalLink,
  ShieldCheck,
  Settings,
  Check,
} from 'lucide-react'
import { normalizePrivacyMode, PRIVACY_HISTORY_DESCRIPTIONS, PRIVACY_MODE_DESCRIPTIONS, type PrivacyMode } from './ai/types'

import { ApiError, requestJson } from '../lib/api'
import { useTheme } from '../context/ThemeContext'
import { HevyStatus } from '../types'
import { Modal, FormField, Input, Select, Button, StatusBadge } from './ui'
import './BioIntelligenceTheme.css'

interface AISettingsModalProps {
  isOpen: boolean
  onClose: () => void
  onRefreshSettings?: () => void
  onSyncZeppFull?: () => void
  isSyncingZepp?: boolean
  onOpenOnboarding?: () => void
}

type Provider = 'openai' | 'anthropic' | 'openrouter'
const sections = [
  { key: 'ai', label: 'Inteligência Artificial', icon: Sparkles },
  { key: 'integrations', label: 'Integrações e Hevy', icon: Dumbbell },
  { key: 'general', label: 'Geral', icon: Settings },
] as const

type ModalTab = typeof sections[number]['key']

type SettingsPayload = {
  active_provider?: Provider
  selected_model?: string
  privacy_mode?: PrivacyMode
  has_openai_key?: boolean
  has_anthropic_key?: boolean
  has_openrouter_key?: boolean
  openai_api_key_masked?: string
  anthropic_api_key_masked?: string
  openrouter_api_key_masked?: string
}

export const AISettingsModal: React.FC<AISettingsModalProps> = ({
  isOpen,
  onClose,
  onRefreshSettings,
  onSyncZeppFull,
  isSyncingZepp = false,
  onOpenOnboarding,
}) => {
  const { theme, setTheme } = useTheme()
  const formId = useId()
  const [modalTab, setModalTab] = useState<ModalTab>('ai')

  // Estado de IA
  const [activeProvider, setActiveProvider] = useState<Provider>('openrouter')
  const [selectedModel, setSelectedModel] = useState('deepseek/deepseek-v4-flash-0731')
  const [privacyMode, setPrivacyMode] = useState<PrivacyMode>('minimal')
  const [openaiKey, setOpenaiKey] = useState('')
  const [anthropicKey, setAnthropicKey] = useState('')
  const [openrouterKey, setOpenrouterKey] = useState('')
  const [hasOpenaiKey, setHasOpenaiKey] = useState(false)
  const [hasAnthropicKey, setHasAnthropicKey] = useState(false)
  const [hasOpenrouterKey, setHasOpenrouterKey] = useState(false)
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [isTesting, setIsTesting] = useState(false)
  const [isSaving, setIsSaving] = useState(false)

  // Estado de Integrações (Hevy)
  const [hevyKey, setHevyKey] = useState('')
  const [hevyStatus, setHevyStatus] = useState<HevyStatus | null>(null)
  const [isSavingHevy, setIsSavingHevy] = useState(false)
  const [hevyFeedback, setHevyFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(null)

  useEffect(() => {
    if (!isOpen) return

    setTestResult(null)
    setSaveError(null)
    setHevyFeedback(null)

    // Carrega configurações de IA
    void requestJson<SettingsPayload>('/api/ai/settings')
      .then((res) => {
        setActiveProvider(res.active_provider || 'openrouter')
        setSelectedModel(res.selected_model || 'deepseek/deepseek-v4-flash-0731')
        setPrivacyMode(normalizePrivacyMode(res.privacy_mode))

        setHasOpenaiKey(Boolean(res.has_openai_key))
        setHasAnthropicKey(Boolean(res.has_anthropic_key))
        setHasOpenrouterKey(Boolean(res.has_openrouter_key))

        setOpenaiKey(res.openai_api_key_masked || '')
        setAnthropicKey(res.anthropic_api_key_masked || '')
        setOpenrouterKey(res.openrouter_api_key_masked || '')
      })
      .catch((caught) => {
        setSaveError(caught instanceof ApiError ? caught.message : 'Não foi possível carregar as configurações de IA.')
      })

    // Carrega status da API do Hevy
    void requestJson<HevyStatus>('/api/workouts/hevy/status')
      .then((res) => {
        setHevyStatus(res)
        if (res.masked_api_key) {
          setHevyKey(res.masked_api_key)
        }
      })
      .catch(() => {})
  }, [isOpen])

  const providerMetaMap: Record<
    Provider,
    {
      id: Provider
      label: string
      keyId: string
      keyVal: string
      setKeyVal: (v: string) => void
      hasKey: boolean
      placeholder: string
      description: string
      keyLabel: string
    }
  > = {
    openrouter: {
      id: 'openrouter',
      label: 'OpenRouter',
      keyId: 'openrouter-api-key',
      keyVal: openrouterKey,
      setKeyVal: setOpenrouterKey,
      hasKey: hasOpenrouterKey,
      placeholder: 'sk-or-v1-... ou mantenha mascarada',
      description: 'Acesso a múltiplos modelos como DeepSeek v4 Flash, Gemini e Claude via roteador.',
      keyLabel: 'Chave API OpenRouter',
    },
    openai: {
      id: 'openai',
      label: 'OpenAI',
      keyId: 'openai-api-key',
      keyVal: openaiKey,
      setKeyVal: setOpenaiKey,
      hasKey: hasOpenaiKey,
      placeholder: 'sk-proj-... ou mantenha mascarada',
      description: 'Acesso direto à API da OpenAI (GPT-4o, GPT-4o Mini, o3-mini).',
      keyLabel: 'Chave API OpenAI',
    },
    anthropic: {
      id: 'anthropic',
      label: 'Anthropic',
      keyId: 'anthropic-api-key',
      keyVal: anthropicKey,
      setKeyVal: setAnthropicKey,
      hasKey: hasAnthropicKey,
      placeholder: 'sk-ant-... ou mantenha mascarada',
      description: 'Acesso direto à API da Anthropic (Claude 3.5 Sonnet, Claude 3.5 Haiku).',
      keyLabel: 'Chave API Anthropic',
    },
  }

  const activeMeta = providerMetaMap[activeProvider]
  const otherProviders = (['openrouter', 'openai', 'anthropic'] as Provider[]).filter((p) => p !== activeProvider)

  if (!isOpen) return null

  // Testar conexão de IA
  const handleTestConnection = async () => {
    setIsTesting(true)
    setTestResult(null)

    try {
      const res = await requestJson<{ success?: boolean; message?: string }>('/api/ai/test-connection', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          provider: activeProvider,
          model: selectedModel,
          api_key:
            activeProvider === 'openrouter'
              ? openrouterKey
              : activeProvider === 'openai'
                ? openaiKey
                : anthropicKey,
        }),
      })

      setTestResult({
        success: Boolean(res.success),
        message: res.message || (res.success ? 'Conexão testada com sucesso.' : 'Não foi possível validar a chave.'),
      })
    } catch (caught) {
      setTestResult({
        success: false,
        message: caught instanceof ApiError ? caught.message : 'Não foi possível falar com o servidor. Verifique sua conexão e tente novamente.',
      })
    } finally {
      setIsTesting(false)
    }
  }

  // Salvar IA
  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault()
    setIsSaving(true)
    setSaveError(null)

    try {
      await requestJson('/api/ai/settings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          active_provider: activeProvider,
          selected_model: selectedModel,
          privacy_mode: privacyMode,
          openai_api_key: openaiKey,
          anthropic_api_key: anthropicKey,
          openrouter_api_key: openrouterKey,
        }),
      })
      onRefreshSettings?.()
      onClose()
    } catch (caught) {
      setSaveError(caught instanceof ApiError ? caught.message : 'Não foi possível salvar as configurações.')
    } finally {
      setIsSaving(false)
    }
  }

  // Testar ou Salvar Chave Hevy
  const handleSaveHevy = async () => {
    if (!hevyKey.trim()) {
      setHevyFeedback({ type: 'error', message: 'Informe uma chave de API válida para continuar.' })
      return
    }

    setIsSavingHevy(true)
    setHevyFeedback(null)

    try {
      const res = await requestJson<{ status: string; message: string; user: any; masked_api_key: string }>(
        '/api/workouts/hevy/credentials',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ api_key: hevyKey.trim() }),
        }
      )

      setHevyFeedback({
        type: 'success',
        message: `Hevy conectado com sucesso. Conta: ${res.user?.name || 'Usuário Hevy'}.`,
      })
      setHevyKey(res.masked_api_key)
      setHevyStatus({
        connected: true,
        has_api_key: true,
        masked_api_key: res.masked_api_key,
        user: res.user,
      })
    } catch (err: any) {
      setHevyFeedback({
        type: 'error',
        message: err?.message || 'Não foi possível validar a chave da API do Hevy.',
      })
    } finally {
      setIsSavingHevy(false)
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      className="bio-intelligence-theme bio-intelligence-settings"
      onClose={onClose}
      title="Configurações"
      description="Preferências do sistema, integrações, IA e assistente guiado"
      icon={
        <div className="p-2.5 rounded-2xl bg-surface-tint text-brand border border-border-default shrink-0">
          <Settings className="h-6 w-6" />
        </div>
      }
      size="lg"
      closeButtonAriaLabel="Fechar"
      contentClassName="settings-content"
      footer={modalTab === 'ai' && (
        <div className="space-y-2">
          {saveError && <p className="settings-note text-state-alert" role="alert">{saveError}</p>}
          <div className="settings-footer">
            <Button type="button" variant="outline" size="sm" onClick={onClose}>
              Cancelar
            </Button>
            <Button
              type="submit"
              form={formId}
              variant="primary"
              size="sm"
              disabled={isSaving}
              loading={isSaving}
            >
              {isSaving ? 'Salvando...' : 'Salvar Configurações'}
            </Button>
          </div>
        </div>
      )}
    >
      <div role="group" aria-label="Seções de Configurações" className="settings-sections">
        {sections.map(({ key, label, icon: Icon }) => (
          <Button
            key={key}
            type="button"
            variant="ghost"
            size="sm"
            aria-pressed={modalTab === key}
            onClick={() => setModalTab(key)}
            leftIcon={Icon}
            className="settings-section-button"
          >
            {label}
          </Button>
        ))}
      </div>

      {modalTab === 'general' && (
        <div className="settings-groups">
          <section className="settings-panel" aria-labelledby="settings-appearance">
            <h3 id="settings-appearance">Aparência</h3>
            <p>Escolha o tema visual utilizado pelo Longevidade Hub.</p>
            <fieldset className="settings-theme-options" role="radiogroup" aria-label="Tema visual">
              {([
                { value: 'light', label: 'Claro', icon: Sun },
                { value: 'dark', label: 'Escuro', icon: Moon },
              ] as const).map(({ value, label, icon: Icon }) => (
                <label className="settings-theme-choice" key={value}>
                  <Input type="radio" name={formId + '-theme'} value={value} checked={theme === value} onChange={() => setTheme(value)} />
                  <Icon size={18} aria-hidden="true" />
                  {label}
                </label>
              ))}
            </fieldset>
          </section>
          {onOpenOnboarding && (
            <section className="settings-panel settings-guided" aria-labelledby="settings-guided">
              <div>
                <h3 id="settings-guided">Configuração guiada</h3>
                <p>Revise perfil, dispositivos e provedores de IA com o assistente.</p>
              </div>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => {
                  onClose()
                  onOpenOnboarding()
                }}
                leftIcon={Sparkles}
              >
                Assistente de Onboarding
              </Button>
            </section>
          )}
        </div>
      )}

      {modalTab === 'ai' && (
        <form id={formId} onSubmit={handleSave} className="settings-groups">
          {/* Provedor de IA */}
          <section className="settings-panel space-y-3" aria-labelledby="settings-provider">
            <div className="settings-panel-heading">
              <h3 id="settings-provider">Provedor e modelo</h3>
              <span className="font-semibold text-brand">Ativo: {activeMeta.label}</span>
            </div>
            <div className="settings-provider-options" role="group" aria-label="Provedor de IA">
              {(['openrouter', 'openai', 'anthropic'] as Provider[]).map((prov) => {
                const meta = providerMetaMap[prov]
                const isSelected = activeProvider === prov
                return (
                  <Button
                    key={prov}
                    type="button"
                    variant="ghost"
                    size="sm"
                    aria-pressed={isSelected}
                    onClick={() => {
                      setActiveProvider(prov)
                      if (prov === 'openrouter') setSelectedModel('deepseek/deepseek-v4-flash-0731')
                      if (prov === 'openai') setSelectedModel('gpt-4o')
                      if (prov === 'anthropic') setSelectedModel('claude-3-5-sonnet-20241022')
                    }}
                    className="settings-provider-choice"
                  >
                    <span>{meta.label}</span>
                    <span className="flex items-center gap-1 font-normal text-content-secondary">
                      {meta.hasKey ? 'No cofre' : 'Sem chave'}
                      {isSelected && <Check size={14} aria-hidden="true" />}
                    </span>
                  </Button>
                )
              })}
            </div>

            {/* Seletor de Modelos */}
            <FormField id="ai-model-select" label="Modelo de IA Selecionado:">
              <Select
                id="ai-model-select"
                aria-label="Modelo de IA Selecionado"
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
              >
                {activeProvider === 'openrouter' && (
                  <>
                    <option value="deepseek/deepseek-v4-flash-0731">DeepSeek v4 Flash (Recomendado - Análise avançada)</option>
                    <option value="google/gemini-2.5-flash">Google Gemini 2.5 Flash (Ultra Rápido)</option>
                    <option value="deepseek/deepseek-r1">DeepSeek R1 (Raciocínio Profundo)</option>
                    <option value="anthropic/claude-3.5-sonnet">Anthropic Claude 3.5 Sonnet (via OpenRouter)</option>
                    <option value="openai/gpt-4o">OpenAI GPT-4o (via OpenRouter)</option>
                  </>
                )}
                {activeProvider === 'openai' && (
                  <>
                    <option value="gpt-4o-mini">GPT-4o Mini (Rápido e Eficiente)</option>
                    <option value="gpt-4o">GPT-4o (Máxima Precisão)</option>
                    <option value="o3-mini">OpenAI o3 Mini (Raciocínio Matemático)</option>
                  </>
                )}
                {activeProvider === 'anthropic' && (
                  <>
                    <option value="claude-3-5-sonnet-20241022">Claude 3.5 Sonnet (Recomendado Anthropic)</option>
                    <option value="claude-3-5-haiku-20241022">Claude 3.5 Haiku (Mais Rápido)</option>
                  </>
                )}
              </Select>
            </FormField>
          </section>

          <section className="settings-panel space-y-2" aria-labelledby="settings-privacy">
            <h3 id="settings-privacy">Privacidade</h3>
            <FormField id="ai-privacy-mode" label="Modo de privacidade do contexto IA">
              <Select
                id="ai-privacy-mode"
                aria-label="Modo de privacidade do contexto IA"
                value={privacyMode}
                onChange={(event) => setPrivacyMode(normalizePrivacyMode(event.target.value))}
              >
                <option value="minimal">Mínimo (padrão)</option>
                <option value="full">Completo (opcional)</option>
              </Select>
            </FormField>
            <p className="settings-note">
              {PRIVACY_MODE_DESCRIPTIONS[privacyMode]} {PRIVACY_HISTORY_DESCRIPTIONS[privacyMode]}
            </p>
            {privacyMode === 'full' && (
              <div role="alert" className="settings-note settings-note-warning">
                <AlertCircle className="h-4 w-4 shrink-0 text-amber-600 dark:text-amber-300" />
                <span>O modo completo compartilha mais informações do seu perfil e histórico com a IA. Confira o que será enviado antes de continuar.</span>
              </div>
            )}
          </section>

          <section className="settings-panel space-y-3" aria-labelledby="settings-credentials">
            <div className="settings-panel-heading">
              <h3 id="settings-credentials" className="flex items-center gap-1.5">
                <Key className="h-3.5 w-3.5 text-cyan-500" />
                Chave API — {activeMeta.label} (Provedor Selecionado)
              </h3>
              <StatusBadge variant={activeMeta.hasKey ? 'success' : 'warning'} dot>
                {activeMeta.hasKey ? 'Chave Configurada' : 'Chave não configurada'}
              </StatusBadge>
            </div>

            {/* Input Chave Provedor Ativo */}
            <div className="space-y-2">
              <FormField
                id={activeMeta.keyId}
                label={
                  <span className="flex items-center justify-between w-full">
                    <span>{activeMeta.keyLabel}</span>
                    {activeMeta.hasKey && (
                      <span className="text-emerald-600 dark:text-emerald-400 font-semibold text-xs">
                        Cofre do Windows
                      </span>
                    )}
                  </span>
                }
              >
                <Input
                  id={activeMeta.keyId}
                  type="password"
                  placeholder={activeMeta.placeholder}
                  value={activeMeta.keyVal}
                  onChange={(event) => activeMeta.setKeyVal(event.target.value)}
                  className="font-mono"
                />
              </FormField>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {activeMeta.description}
              </p>
            </div>

            {/* Gerenciar outros provedores */}
            <details className="group settings-note">
              <summary className="settings-details-summary">
                <span>Gerenciar chaves dos outros provedores ({otherProviders.map((p) => providerMetaMap[p].label).join(', ')})</span>
                <span aria-hidden="true" className="group-open:rotate-180">▾</span>
              </summary>
              <div className="mt-3 space-y-3 pt-3 border-t border-slate-200 dark:border-slate-800">
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  As chaves ficam no cofre de credenciais local do Windows. Campos vazios ou valores mascarados preservam o estado atual no backend.
                </p>
                {otherProviders.map((prov) => {
                  const meta = providerMetaMap[prov]
                  return (
                    <div key={prov} className="space-y-1">
                      <FormField
                        id={meta.keyId}
                        label={
                          <span className="flex items-center justify-between w-full">
                            <span>{meta.keyLabel}</span>
                            {meta.hasKey && (
                              <span className="text-emerald-600 dark:text-emerald-400 font-semibold text-xs">
                                Cofre do Windows
                              </span>
                            )}
                          </span>
                        }
                      >
                        <Input
                          id={meta.keyId}
                          type="password"
                          placeholder={meta.placeholder}
                          value={meta.keyVal}
                          onChange={(event) => meta.setKeyVal(event.target.value)}
                          className="font-mono"
                        />
                      </FormField>
                    </div>
                  )
                })}
              </div>
            </details>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={handleTestConnection}
              disabled={isTesting}
              loading={isTesting}
              leftIcon={RefreshCw}
            >
              {isTesting ? `Testando ${activeMeta.label}...` : `Testar Chave (${activeMeta.label})`}
            </Button>
            {testResult && (
              <div className="settings-note" role="status">
                {testResult.success ? <CheckCircle2 className="h-4 w-4 shrink-0 text-state-favorable" aria-hidden="true" /> : <AlertCircle className="h-4 w-4 shrink-0 text-state-alert" aria-hidden="true" />}
                <span>{testResult.message}</span>
              </div>
            )}
          </section>
        </form>
      )}

      {/* Conteúdo Aba Integrações & Wearables */}
      {modalTab === 'integrations' && (
        <div className="settings-groups">
          {/* Card Hevy */}
          <div className="settings-panel space-y-3">
            <div className="settings-panel-heading">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-xl bg-purple-500/10 text-purple-400 border border-purple-500/20">
                  <Dumbbell className="h-5 w-5" />
                </div>
                <div>
                  <h3>Hevy Public API</h3>
                  <p className="text-content-secondary">Sincronização de treinos de força, séries, repetições e cargas.</p>
                </div>
              </div>

              <StatusBadge variant={hevyStatus?.connected ? 'success' : 'warning'} dot>
                {hevyStatus?.connected ? 'Conectado' : 'Pendente'}
              </StatusBadge>
            </div>

            {hevyStatus?.user && (
              <div className="settings-note">
                <span>Atleta conectado: <strong>{hevyStatus.user.name}</strong></span>
                {hevyStatus.user.url && (
                  <a
                    href={hevyStatus.user.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-purple-400 hover:underline flex items-center gap-1 font-semibold"
                  >
                    Perfil Hevy <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
            )}

            {/* Input Hevy API Key */}
            <div>
              <FormField
                id="hevy-key-input"
                label="Chave de API do Hevy (UUID)"
              >
                <Input
                  id="hevy-key-input"
                  type="password"
                  placeholder="Insira a chave do Hevy"
                  value={hevyKey}
                  onChange={(e) => setHevyKey(e.target.value)}
                  className="font-mono"
                />
              </FormField>
              <a
                href="https://hevy.com/settings?developer"
                target="_blank"
                rel="noreferrer"
                className="settings-link"
              >
                Obter Chave no Hevy Pro <ExternalLink size={14} aria-hidden="true" />
              </a>
            </div>

            {hevyFeedback && (
              <div
                className={`p-3 rounded-xl border text-xs flex items-center gap-2 ${
                  hevyFeedback.type === 'success'
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-400'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-700 dark:text-rose-400'
                }`}
              >
                {hevyFeedback.type === 'success' ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                ) : (
                  <AlertCircle className="h-4 w-4 shrink-0" />
                )}
                <span>{hevyFeedback.message}</span>
              </div>
            )}

            <div className="flex items-center justify-end gap-2 pt-1">
              <Button
                type="button"
                variant="primary"
                size="sm"
                onClick={handleSaveHevy}
                disabled={isSavingHevy}
                loading={isSavingHevy}
                leftIcon={RefreshCw}
              >
                {isSavingHevy ? 'Testando e salvando...' : 'Testar e salvar Hevy'}
              </Button>
            </div>
          </div>

          {/* Outras Integrações */}
          <div className="settings-panel space-y-3">
            <div className="settings-panel-heading">
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-emerald-500" />
                <h3>Zepp / Amazfit</h3>
              </div>
                <StatusBadge variant="success" dot>Pronto para Sincronização</StatusBadge>
            </div>
            <p className="text-content-secondary">
              Os dados de corrida, cardio e métricas diárias são importados diretamente dos snapshots do Zepp Life / Amazfit.
            </p>

            {onSyncZeppFull && (
              <div className="pt-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-t border-slate-200/80 dark:border-slate-800/80">
                <div className="space-y-0.5">
                  <span className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Reimportação Histórica Total
                  </span>
                  <p className="text-content-secondary">
                    Baixa e reconcilia todo o histórico de atividades e métricas desde o início (2022).
                  </p>
                </div>
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  onClick={onSyncZeppFull}
                  disabled={isSyncingZepp}
                  loading={isSyncingZepp}
                  leftIcon={RefreshCw}
                                    >
                  {isSyncingZepp ? 'Sincronizando...' : 'Sincronizar tudo'}
                </Button>
              </div>
            )}
          </div>
        </div>
      )}
    </Modal>
  )
}
