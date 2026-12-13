import React, { useCallback, useEffect, useState } from 'react';
import {
  Check,
  Copy,
  Eye,
  EyeOff,
  KeyRound,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
  UserCheck,
  UserX,
} from 'lucide-react';
import { ApiError, requestJson } from '../../lib/api';
import { buildPersonalPortalShareUrl, isLoopbackHostname } from '../../lib/shareUrl';
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Checkbox,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  FormField,
  IconButton,
  Input,
  LoadingIndicator,
  Modal,
  StatusBadge,
  useToast,
} from '../ui';

export interface TrainerAccount {
  username: string;
  name: string;
  role: string;
  is_active: boolean;
  must_change_password: boolean;
  created_at?: string | null;
  last_login?: string | null;
}

export interface ProfileAccessSectionProps {
  publicUrl?: string | null;
}

function formatDateTimePtBr(value?: string | null): string {
  if (!value) return 'Nunca acessou';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(parsed);
}

export const ProfileAccessSection: React.FC<ProfileAccessSectionProps> = ({ publicUrl }) => {
  const { showToast } = useToast();
  const [accounts, setAccounts] = useState<TrainerAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedLink, setCopiedLink] = useState(false);

  // Modal de criação
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [createUsername, setCreateUsername] = useState('');
  const [createName, setCreateName] = useState('');
  const [createPassword, setCreatePassword] = useState('');
  const [showCreatePassword, setShowCreatePassword] = useState(false);
  const [createForceChange, setCreateForceChange] = useState(true);
  const [createBusy, setCreateBusy] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  // Modal de redefinição de senha
  const [resetTarget, setResetTarget] = useState<TrainerAccount | null>(null);
  const [resetPassword, setResetPassword] = useState('');
  const [showResetPassword, setShowResetPassword] = useState(false);
  const [resetForceChange, setResetForceChange] = useState(true);
  const [resetBusy, setResetBusy] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);

  // Confirmação de exclusão e estado de ação em linha
  const [toggleTarget, setToggleTarget] = useState<TrainerAccount | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<TrainerAccount | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [togglingUser, setTogglingUser] = useState<string | null>(null);

  const shareUrl = buildPersonalPortalShareUrl(publicUrl);
  const usingLoopbackWithoutPublicUrl =
    !publicUrl &&
    typeof window !== 'undefined' &&
    isLoopbackHostname(window.location.hostname);

  const fetchAccounts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await requestJson<TrainerAccount[]>('/api/personal/accounts');
      setAccounts(Array.isArray(data) ? data : []);
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : 'Não foi possível carregar as contas de personal.';
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchAccounts();
  }, [fetchAccounts]);

  const handleCopyShareUrl = async () => {
    try {
      if (!navigator.clipboard?.writeText) {
        throw new Error('Clipboard unavailable');
      }
      await navigator.clipboard.writeText(shareUrl);
      setCopiedLink(true);
      showToast({
        title: 'Link copiado',
        message: 'Endereço do Portal do Personal copiado para a área de transferência.',
        type: 'success',
      });
      setTimeout(() => setCopiedLink(false), 2500);
    } catch {
      showToast({
        title: 'Copie manualmente',
        message: shareUrl,
        type: 'error',
      });
    }
  };

  const resetCreateForm = () => {
    setCreateUsername('');
    setCreateName('');
    setCreatePassword('');
    setShowCreatePassword(false);
    setCreateForceChange(true);
    setCreateError(null);
  };

  const handleCreateAccount = async (event: React.FormEvent) => {
    event.preventDefault();
    const cleanUser = createUsername.trim().toLowerCase();
    const cleanName = createName.trim();
    if (!/^[a-z0-9._-]{3,64}$/.test(cleanUser)) {
      setCreateError('Use de 3 a 64 caracteres (a-z, 0-9, ponto, hífen ou sublinhado).');
      return;
    }
    if (!cleanName) {
      setCreateError('Informe o nome de exibição do personal.');
      return;
    }
    if (createPassword.length < 12) {
      setCreateError('A senha inicial precisa ter pelo menos 12 caracteres.');
      return;
    }

    setCreateBusy(true);
    setCreateError(null);
    try {
      const created = await requestJson<TrainerAccount>('/api/personal/accounts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: cleanUser,
          name: cleanName,
          password: createPassword,
          must_change_password: createForceChange,
        }),
      });
      setAccounts((prev) => [...prev, created].sort((a, b) => a.username.localeCompare(b.username)));
      setShowCreateModal(false);
      resetCreateForm();
      showToast({
        title: 'Conta criada',
        message: `Acesso de ${created.name} (${created.username}) cadastrado com sucesso.`,
        type: 'success',
      });
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : 'Falha ao cadastrar personal.');
    } finally {
      setCreateBusy(false);
    }
  };

  const handleToggleActive = async (account: TrainerAccount) => {
    setTogglingUser(account.username);
    try {
      const updated = await requestJson<TrainerAccount>(
        `/api/personal/accounts/${encodeURIComponent(account.username)}`,
        {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ is_active: !account.is_active }),
        }
      );
      setAccounts((prev) => prev.map((item) => (item.username === updated.username ? updated : item)));
      showToast({
        title: updated.is_active ? 'Conta reativada' : 'Conta desativada',
        message: updated.is_active
          ? `${updated.name} pode acessar o Portal do Personal novamente.`
          : `Sessões ativas de ${updated.name} foram revogadas imediatamente.`,
        type: 'success',
      });
    } catch (err) {
      showToast({
        title: 'Não foi possível atualizar',
        message: err instanceof Error ? err.message : 'Erro ao alterar status da conta.',
        type: 'error',
      });
    } finally {
      setTogglingUser(null);
      setToggleTarget(null);
    }
  };

  const handleResetPasswordSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!resetTarget) return;
    if (resetPassword.length < 12) {
      setResetError('A nova senha deve conter pelo menos 12 caracteres.');
      return;
    }
    setResetBusy(true);
    setResetError(null);
    try {
      const updated = await requestJson<TrainerAccount>(
        `/api/personal/accounts/${encodeURIComponent(resetTarget.username)}/reset-password`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            new_password: resetPassword,
            must_change_password: resetForceChange,
          }),
        }
      );
      setAccounts((prev) => prev.map((item) => (item.username === updated.username ? updated : item)));
      setResetTarget(null);
      setResetPassword('');
      setShowResetPassword(false);
      showToast({
        title: 'Senha redefinida',
        message: `Sessões anteriores de ${updated.name} foram encerradas.`,
        type: 'success',
      });
    } catch (err) {
      setResetError(err instanceof Error ? err.message : 'Não foi possível redefinir a senha.');
    } finally {
      setResetBusy(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleteBusy(true);
    try {
      await requestJson(`/api/personal/accounts/${encodeURIComponent(deleteTarget.username)}`, {
        method: 'DELETE',
      });
      setAccounts((prev) => prev.filter((item) => item.username !== deleteTarget.username));
      showToast({
        title: 'Conta removida',
        message: `O acesso de ${deleteTarget.name} foi excluído permanentemente.`,
        type: 'success',
      });
      setDeleteTarget(null);
    } catch (err) {
      showToast({
        title: 'Erro ao remover conta',
        message: err instanceof Error ? err.message : 'Falha ao excluir conta.',
        type: 'error',
      });
    } finally {
      setDeleteBusy(false);
    }
  };

  return (
    <div className="space-y-6 animate-fadeIn" role="region" aria-label="Gestão de Acessos e Personal">
      <section className="space-y-2 rounded-radius-xl border border-border-default p-4 text-sm">
        <h3 className="font-bold">Permissões e privacidade</h3>
        <p>O proprietário gerencia o Hub. O Personal pode consultar exames e avaliações físicas e baixar fotos e arquivos ZIP. O portal não permite editar a base.</p>
        <p>Revogar o acesso não apaga cópias baixadas. Metas e pareceres locais ficam no perfil do navegador e podem ser vistos por outras contas nesse perfil. Em dispositivos compartilhados, use perfis separados.</p>
      </section>
      {/* Card de URL Compartilhável */}
      <Card surface="default">
        <CardHeader>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-start gap-3">
              <div className="p-2.5 rounded-radius-md bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border border-cyan-500/20 shrink-0">
                <ShieldCheck className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <CardTitle>Portal do Personal Trainer</CardTitle>
                <CardDescription>
                  Acesso restrito somente leitura a exames laboratoriais, avaliações físicas e fotografias corporais.
                </CardDescription>
              </div>
            </div>
            <Button
              variant="secondary"
              size="sm"
              leftIcon={copiedLink ? Check : Copy}
              onClick={handleCopyShareUrl}
            >
              {copiedLink ? 'Link copiado' : 'Copiar link do portal'}
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="px-3 py-2 rounded-radius-md border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-950/60 font-mono text-xs text-slate-700 dark:text-slate-300 break-all">
            {shareUrl}
          </div>
          {usingLoopbackWithoutPublicUrl && (
            <p className="text-xs text-amber-700 dark:text-amber-300">
              Você está acessando via endereço local. Para compartilhar na rede ou externamente, defina{' '}
              <code className="font-mono">LONGEVIDADE_PUBLIC_URL</code> no arquivo <code className="font-mono">.env</code>.
            </p>
          )}
        </CardContent>
      </Card>

      {/* Card de Contas de Personal */}
      <Card surface="default">
        <CardHeader>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-start gap-3">
              <div className="p-2.5 rounded-radius-md bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 shrink-0">
                <KeyRound className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <CardTitle>Contas de Personal Cadastradas</CardTitle>
                <CardDescription>
                  Gerencie quem pode entrar no portal. Desativar ou redefinir senha revoga sessões ativas na hora.
                </CardDescription>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                leftIcon={RefreshCw}
                onClick={() => void fetchAccounts()}
                disabled={loading}
              >
                Atualizar
              </Button>
              <Button
                variant="primary"
                size="sm"
                leftIcon={Plus}
                onClick={() => {
                  resetCreateForm();
                  setShowCreateModal(true);
                }}
              >
                Novo Personal
              </Button>
            </div>
          </div>
        </CardHeader>

        <CardContent>
          {loading ? (
            <div className="py-8 flex justify-center">
              <LoadingIndicator label="Carregando contas de acesso..." size="md" />
            </div>
          ) : error ? (
            <ErrorState
              title="Erro ao carregar contas"
              message={error}
              onRetry={() => void fetchAccounts()}
            />
          ) : accounts.length === 0 ? (
            <EmptyState
              icon={KeyRound}
              title="Nenhuma conta de personal cadastrada"
              description="Cadastre um usuário com senha forte (mínimo 12 caracteres) para compartilhar avaliações e exames com seu treinador."
              action={{
                label: 'Cadastrar primeiro personal',
                onClick: () => {
                  resetCreateForm();
                  setShowCreateModal(true);
                },
              }}
            />
          ) : (
            <div className="space-y-3">
              {accounts.map((account) => (
                <div
                  key={account.username}
                  className="p-4 rounded-radius-lg border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/40 flex flex-col md:flex-row md:items-center justify-between gap-4"
                >
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-bold text-slate-900 dark:text-white">{account.name}</span>
                      <span className="text-xs font-mono px-2 py-0.5 rounded-radius-sm bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300">
                        @{account.username}
                      </span>
                      <StatusBadge variant={account.is_active ? 'success' : 'neutral'}>
                        {account.is_active ? 'Ativo' : 'Desativado'}
                      </StatusBadge>
                      {account.must_change_password && (
                        <StatusBadge variant="warning">Troca pendente</StatusBadge>
                      )}
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Último acesso: {formatDateTimePtBr(account.last_login)}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <Button
                      variant="secondary"
                      size="sm"
                      leftIcon={account.is_active ? UserX : UserCheck}
                      loading={togglingUser === account.username}
                      onClick={() => setToggleTarget(account)}
                    >
                      {account.is_active ? 'Desativar' : 'Reativar'}
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      leftIcon={KeyRound}
                      onClick={() => {
                        setResetTarget(account);
                        setResetPassword('');
                        setShowResetPassword(false);
                        setResetForceChange(true);
                        setResetError(null);
                      }}
                    >
                      Redefinir senha
                    </Button>
                    <IconButton
                      icon={Trash2}
                      variant="destructive"
                      size="sm"
                      aria-label={`Excluir conta ${account.username}`}
                      title={`Excluir conta ${account.username}`}
                      onClick={() => setDeleteTarget(account)}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Modal Criar Personal */}
      <Modal
        isOpen={showCreateModal}
        onClose={() => setShowCreateModal(false)}
        title="Novo acesso de Personal Trainer"
        description="Crie uma credencial exclusiva com senha forte de no mínimo 12 caracteres."
        size="md"
      >
        <form onSubmit={handleCreateAccount} className="space-y-4">
          <FormField
            id="new-trainer-username"
            label="Usuário"
            helperText="De 3 a 64 caracteres em minúsculas (a-z, 0-9, ., _, -)."
            required
          >
            <Input
              id="new-trainer-username"
              value={createUsername}
              onChange={(e) => setCreateUsername(e.target.value)}
              placeholder="ex.: coach.silva"
              autoComplete="off"
              required
              disabled={createBusy}
            />
          </FormField>

          <FormField id="new-trainer-name" label="Nome de exibição" required>
            <Input
              id="new-trainer-name"
              value={createName}
              onChange={(e) => setCreateName(e.target.value)}
              placeholder="Nome do treinador"
              required
              disabled={createBusy}
            />
          </FormField>

          <FormField
            id="new-trainer-password"
            label="Senha inicial"
            helperText="Mínimo 12 caracteres. Recomende uma combinação única."
            required
          >
            <div className="relative">
              <Input
                id="new-trainer-password"
                type={showCreatePassword ? 'text' : 'password'}
                value={createPassword}
                onChange={(e) => setCreatePassword(e.target.value)}
                placeholder="Mínimo 12 caracteres"
                className="pr-11"
                required
                disabled={createBusy}
              />
              <div className="absolute right-1.5 top-1/2 -translate-y-1/2">
                <IconButton
                  icon={showCreatePassword ? EyeOff : Eye}
                  variant="ghost"
                  size="sm"
                  aria-label={showCreatePassword ? 'Ocultar senha' : 'Exibir senha'}
                  onClick={() => setShowCreatePassword((prev) => !prev)}
                  disabled={createBusy}
                />
              </div>
            </div>
          </FormField>

          <label
            htmlFor="new-trainer-force-change"
            className="flex items-center gap-2.5 text-xs text-slate-700 dark:text-slate-300 cursor-pointer"
          >
            <Checkbox
              id="new-trainer-force-change"
              checked={createForceChange}
              onChange={(e) => setCreateForceChange(e.target.checked)}
              disabled={createBusy}
            />
            <span>Exigir troca da senha no primeiro acesso</span>
          </label>

          {createError && (
            <p role="alert" className="text-xs text-rose-600 dark:text-rose-400">
              {createError}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setShowCreateModal(false)} disabled={createBusy}>
              Cancelar
            </Button>
            <Button type="submit" variant="primary" loading={createBusy} loadingText="Salvando...">
              Criar conta
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal Redefinir Senha */}
      <Modal
        isOpen={Boolean(resetTarget)}
        onClose={() => setResetTarget(null)}
        title={resetTarget ? `Redefinir senha — ${resetTarget.name}` : 'Redefinir senha'}
        description="Todas as sessões ativas desse usuário serão encerradas imediatamente."
        size="md"
      >
        <form onSubmit={handleResetPasswordSubmit} className="space-y-4">
          <FormField
            id="reset-trainer-password"
            label="Nova senha"
            helperText="Mínimo 12 caracteres."
            required
          >
            <div className="relative">
              <Input
                id="reset-trainer-password"
                type={showResetPassword ? 'text' : 'password'}
                value={resetPassword}
                onChange={(e) => setResetPassword(e.target.value)}
                placeholder="Mínimo 12 caracteres"
                className="pr-11"
                required
                disabled={resetBusy}
              />
              <div className="absolute right-1.5 top-1/2 -translate-y-1/2">
                <IconButton
                  icon={showResetPassword ? EyeOff : Eye}
                  variant="ghost"
                  size="sm"
                  aria-label={showResetPassword ? 'Ocultar nova senha' : 'Exibir nova senha'}
                  onClick={() => setShowResetPassword((prev) => !prev)}
                  disabled={resetBusy}
                />
              </div>
            </div>
          </FormField>

          <label
            htmlFor="reset-trainer-force-change"
            className="flex items-center gap-2.5 text-xs text-slate-700 dark:text-slate-300 cursor-pointer"
          >
            <Checkbox
              id="reset-trainer-force-change"
              checked={resetForceChange}
              onChange={(e) => setResetForceChange(e.target.checked)}
              disabled={resetBusy}
            />
            <span>Exigir troca da senha no próximo login</span>
          </label>

          {resetError && (
            <p role="alert" className="text-xs text-rose-600 dark:text-rose-400">
              {resetError}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setResetTarget(null)} disabled={resetBusy}>
              Cancelar
            </Button>
            <Button type="submit" variant="primary" loading={resetBusy} loadingText="Atualizando...">
              Salvar nova senha
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(toggleTarget)}
        title={`${toggleTarget?.is_active ? 'Desativar' : 'Reativar'} acesso de ${toggleTarget?.name}?`}
        description={toggleTarget?.is_active
          ? 'Encerra as sessões deste Personal imediatamente. A conta pode ser reativada, mas será necessário entrar novamente.'
          : 'Permite voltar a consultar exames, avaliações e fotos. Você pode desativar o acesso novamente.'}
        confirmLabel={toggleTarget?.is_active ? 'Confirmar desativação' : 'Confirmar reativação'}
        isDestructive={toggleTarget?.is_active}
        loading={Boolean(togglingUser)}
        onConfirm={() => { if (toggleTarget) void handleToggleActive(toggleTarget); }}
        onClose={() => setToggleTarget(null)}
      />
      {/* Confirmação de Exclusão */}
      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        title={deleteTarget ? `Excluir acesso de ${deleteTarget.name}?` : 'Excluir acesso?'}
        description="A conta será removida permanentemente e qualquer sessão ativa desse personal será revogada."
        confirmLabel="Sim, excluir conta"
        isDestructive
        loading={deleteBusy}
        onConfirm={() => void handleConfirmDelete()}
        onClose={() => setDeleteTarget(null)}
      />
    </div>
  );
};
