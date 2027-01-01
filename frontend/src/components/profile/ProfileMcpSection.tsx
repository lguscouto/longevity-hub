import React, { useEffect, useState } from 'react';
import { Check, ChevronDown, ChevronUp, Copy, Cpu, ShieldAlert } from 'lucide-react';
import { Button, StatusBadge, Switch } from '../ui';
import { requestJson } from '../../lib/api';
import { profileDateFormatter } from '../../lib/profileDate';

export type McpClientKey = 'antigravity' | 'codex' | 'claude' | 'hermes';

export type McpStatusPayload = {
  enabled: boolean;
  read_only: boolean;
  updated_at: string | null;
  server_name: string;
  transport: string;
  version: string;
  database_ready: boolean;
  read_tools_count: number;
  write_tools_count: number;
  total_tools_count: number;
  resources_count: number;
  prompts_count: number;
  snippets: Record<McpClientKey, string>;
};

export interface ProfileMcpSectionProps {
  timeZone?: string | null;
  refreshSignal?: number;
}

const CLIENT_OPTIONS: ReadonlyArray<{ key: McpClientKey; label: string }> = [
  { key: 'antigravity', label: 'Antigravity / Claude / Hermes (JSON)' },
  { key: 'codex', label: 'Codex (TOML)' },
];

function isValidMcpStatus(value: unknown): value is McpStatusPayload {
  return (
    typeof value === 'object' &&
    value !== null &&
    typeof (value as McpStatusPayload).enabled === 'boolean' &&
    typeof (value as McpStatusPayload).read_only === 'boolean'
  );
}

function formatUpdatedAt(value?: string | null, timeZone?: string | null) {
  if (!value) return 'Padrão inicial';
  const date = new Date(value);
  return Number.isFinite(date.getTime())
    ? profileDateFormatter(timeZone, { dateStyle: 'short', timeStyle: 'short' }).format(date)
    : '—';
}

export const ProfileMcpSection: React.FC<ProfileMcpSectionProps> = ({
  timeZone,
  refreshSignal = 0,
}) => {
  const [status, setStatus] = useState<McpStatusPayload | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [localRefresh, setLocalRefresh] = useState(0);
  const [showConfig, setShowConfig] = useState(false);
  const [selectedClient, setSelectedClient] = useState<McpClientKey>('antigravity');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoading(true);
    setErrorMessage(null);

    requestJson<McpStatusPayload>('/api/mcp/status', {
      signal: controller.signal,
      cache: 'no-store',
    })
      .then((data) => {
        if (controller.signal.aborted) return;
        if (isValidMcpStatus(data)) {
          setStatus(data);
        } else {
          setStatus(null);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setErrorMessage('Não foi possível consultar o estado do servidor MCP.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      });

    return () => controller.abort();
  }, [refreshSignal, localRefresh]);

  const updateSettings = async (patch: { enabled?: boolean; read_only?: boolean }) => {
    setIsSaving(true);
    setErrorMessage(null);
    try {
      const updated = await requestJson<McpStatusPayload>('/api/mcp/settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(patch),
        cache: 'no-store',
      });
      if (isValidMcpStatus(updated)) {
        setStatus(updated);
      }
    } catch {
      setErrorMessage('Não foi possível atualizar o estado do servidor MCP. Tente novamente.');
    } finally {
      setIsSaving(false);
    }
  };

  const activeSnippet = status?.snippets?.[selectedClient] ?? '';

  const handleCopySnippet = async () => {
    if (!activeSnippet) return;
    try {
      await navigator.clipboard.writeText(activeSnippet);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setErrorMessage('Não foi possível copiar automaticamente. Selecione o bloco abaixo manualmente.');
    }
  };

  const isEnabled = status?.enabled ?? false;
  const isReadOnly = status?.read_only ?? false;

  return (
    <section
      className="profile-source profile-mcp-section"
      aria-label="Servidor MCP Local para agentes de IA"
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-2.5 min-w-0">
            <div className="p-2 rounded-radius-md bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 shrink-0">
              <Cpu className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h4 className="text-base font-bold text-content-primary">
                  Servidor MCP Local (Agentes de IA)
                </h4>
                {status && (
                  <StatusBadge variant={isEnabled ? 'success' : 'neutral'}>
                    {isEnabled ? 'Ligado' : 'Desligado'}
                  </StatusBadge>
                )}
              </div>
              <p className="text-xs text-content-secondary font-medium mt-0.5">
                Model Context Protocol via stdio · Antigravity, Hermes, Codex e Claude
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span
              id="mcp-enabled-label"
              className="text-sm font-semibold text-content-primary"
            >
              {isLoading ? 'Verificando…' : isEnabled ? 'MCP Ligado' : 'MCP Desligado'}
            </span>
            <Switch
              id="mcp-enabled-switch"
              checked={isEnabled}
              disabled={isLoading || isSaving || !status}
              aria-label="Ligar ou desligar servidor MCP local"
              onCheckedChange={(next) => {
                void updateSettings({ enabled: next });
              }}
            />
          </div>
        </div>

        <p className="text-sm text-content-secondary leading-relaxed">
          Permite que agentes de IA locais consultem métricas diárias, prontidão Hub 3.0, exames,
          67 biomarcadores derivados, treinos, avaliações físicas, fotos e rotina diretamente no
          SQLite local — sem expor porta de rede nem credenciais.
        </p>

        {errorMessage && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-radius-md border border-border-danger bg-rose-500/10 px-3 py-2">
            <p role="alert" className="text-sm text-rose-700 dark:text-rose-300 flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{errorMessage}</span>
            </p>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setLocalRefresh((value) => value + 1)}
            >
              Tentar novamente
            </Button>
          </div>
        )}

        {status && (
          <div className="profile-source-status">
            <p
              className="profile-source-result"
              data-status={isEnabled ? 'success' : 'disconnected'}
            >
              {isEnabled
                ? 'Ativo — agentes locais podem consultar o Longevidade Hub'
                : 'Desligado — chamadas MCP são bloqueadas imediatamente'}
            </p>
            <dl className="profile-source-dates">
              <dt>Transporte</dt>
              <dd className="font-mono text-xs">{status.transport} local (sem porta HTTP)</dd>
              <dt>Tools disponíveis</dt>
              <dd>
                {status.total_tools_count} ({status.read_tools_count} leitura
                {status.write_tools_count > 0 ? ` · ${status.write_tools_count} escrita` : ' · somente leitura'})
              </dd>
              <dt>Resources e prompts</dt>
              <dd>
                {status.resources_count} resources · {status.prompts_count} prompts
              </dd>
              <dt>Última alteração</dt>
              <dd>{formatUpdatedAt(status.updated_at, timeZone)}</dd>
            </dl>
          </div>
        )}

        {status && (
          <div className="profile-mcp-toggle-row">
            <div className="min-w-0">
              <p id="mcp-readonly-label" className="text-sm font-semibold text-content-primary">
                Modo somente leitura
              </p>
              <p className="text-xs text-content-secondary mt-0.5">
                Quando ativo, agentes podem ler todos os dados do Hub, mas ficam impedidos de
                gravar check-ins, suplementos, conformidade ou eventos na timeline.
              </p>
            </div>
            <Switch
              id="mcp-readonly-switch"
              checked={isReadOnly}
              disabled={isLoading || isSaving}
              aria-label="Modo somente leitura do servidor MCP"
              onCheckedChange={(next) => {
                void updateSettings({ read_only: next });
              }}
            />
          </div>
        )}
      </div>

      {status && (
        <div className="profile-mcp-actions">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Button
              variant="secondary"
              size="sm"
              rightIcon={showConfig ? ChevronUp : ChevronDown}
              aria-expanded={showConfig}
              onClick={() => setShowConfig((open) => !open)}
            >
              {showConfig ? 'Ocultar configuração de agentes' : 'Configuração para agentes'}
            </Button>
            <span className="text-xs text-content-secondary">
              Segredos, sessões, chaves de API e GPS bruto permanecem bloqueados.
            </span>
          </div>

          {showConfig && (
            <div className="min-w-0 w-full space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  {CLIENT_OPTIONS.map((option) => (
                    <Button
                      key={option.key}
                      variant={selectedClient === option.key ? 'primary' : 'secondary'}
                      size="sm"
                      onClick={() => {
                        setSelectedClient(option.key);
                        setCopied(false);
                      }}
                    >
                      {option.label}
                    </Button>
                  ))}
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  leftIcon={copied ? Check : Copy}
                  onClick={() => {
                    void handleCopySnippet();
                  }}
                >
                  {copied ? 'Copiado!' : 'Copiar configuração'}
                </Button>
              </div>
              <pre className="profile-mcp-snippet font-mono text-xs">{activeSnippet}</pre>
            </div>
          )}
        </div>
      )}
    </section>
  );
};
