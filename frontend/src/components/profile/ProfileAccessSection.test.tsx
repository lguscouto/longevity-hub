import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ToastProvider } from '../ui';
import { ProfileAccessSection, type TrainerAccount } from './ProfileAccessSection';

const { requestJsonMock, ApiErrorMock } = vi.hoisted(() => {
  class ApiErrorMock extends Error {
    status: number;
    constructor(message: string, status = 400) {
      super(message);
      this.status = status;
    }
  }
  return {
    requestJsonMock: vi.fn(),
    ApiErrorMock,
  };
});

vi.mock('../../lib/api', () => ({
  ApiError: ApiErrorMock,
  requestJson: requestJsonMock,
}));

function renderSection(publicUrl?: string | null) {
  return render(
    <ToastProvider>
      <ProfileAccessSection publicUrl={publicUrl} />
    </ToastProvider>
  );
}

const sampleAccount: TrainerAccount = {
  username: 'coach.silva',
  name: 'Coach Silva',
  role: 'personal_trainer',
  is_active: true,
  must_change_password: false,
  created_at: '2026-11-20T10:00:00Z',
  last_login: null,
};

describe('ProfileAccessSection', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows empty state and loopback hint when publicUrl is omitted on localhost', async () => {
    requestJsonMock.mockResolvedValueOnce([]);
    renderSection(null);

    expect(await screen.findByText('Nenhuma conta de personal cadastrada')).toBeInTheDocument();
    expect(screen.getByText(/LONGEVIDADE_PUBLIC_URL/)).toBeInTheDocument();
  });

  it('displays explicit publicUrl and copies share link to clipboard', async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    });
    requestJsonMock.mockResolvedValueOnce([sampleAccount]);

    renderSection('http://longevidade.local:8887');

    expect(await screen.findByText('Coach Silva')).toBeInTheDocument();
    expect(screen.getByText('http://longevidade.local:8887/#personal')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Copiar link do portal/i }));
    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith('http://longevidade.local:8887/#personal');
    });
  });

  it('renders error state with retry when loading fails', async () => {
    requestJsonMock
      .mockRejectedValueOnce(new ApiErrorMock('Sessão expirada', 401))
      .mockResolvedValueOnce([sampleAccount]);

    const user = userEvent.setup();
    renderSection('http://longevidade.local:8887');

    expect(await screen.findByText('Sessão expirada')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Tentar novamente/i }));
    expect(await screen.findByText('Coach Silva')).toBeInTheDocument();
  });

  it('creates, toggles, resets password, and deletes a trainer account', async () => {
    requestJsonMock.mockResolvedValueOnce([]);
    renderSection('http://longevidade.local:8887');

    await screen.findByText('Nenhuma conta de personal cadastrada');

    // Create
    fireEvent.click(screen.getByRole('button', { name: /Novo Personal/i }));
    fireEvent.change(screen.getByLabelText(/Usuário/i), { target: { value: 'coach.silva' } });
    fireEvent.change(screen.getByLabelText(/Nome de exibição/i), { target: { value: 'Coach Silva' } });
    fireEvent.change(screen.getByLabelText(/Senha inicial/i), { target: { value: 'SenhaInicialForte123!' } });
    requestJsonMock.mockResolvedValueOnce(sampleAccount);
    fireEvent.click(screen.getByRole('button', { name: /Criar conta/i }));

    expect(await screen.findByText('Coach Silva')).toBeInTheDocument();
    expect(screen.getByText('@coach.silva')).toBeInTheDocument();

    // Toggle active -> inactive
    requestJsonMock.mockResolvedValueOnce({ ...sampleAccount, is_active: false });
    fireEvent.click(screen.getByRole('button', { name: /Desativar/i }));
    const calls = requestJsonMock.mock.calls.length;
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }));
    expect(requestJsonMock).toHaveBeenCalledTimes(calls);
    fireEvent.click(screen.getByRole('button', { name: /Desativar/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar desativação' }));
    expect(await screen.findByText('Desativado')).toBeInTheDocument();

    // Reset password
    fireEvent.click(screen.getByRole('button', { name: /Redefinir senha/i }));
    fireEvent.change(await screen.findByLabelText(/^Nova senha/i), {
      target: { value: 'NovaSenhaMuitoForte123!' },
    });
    requestJsonMock.mockResolvedValueOnce({
      ...sampleAccount,
      is_active: false,
      must_change_password: true,
    });
    fireEvent.click(screen.getByRole('button', { name: /Salvar nova senha/i }));
    await waitFor(() => {
      expect(screen.getByText('Troca pendente')).toBeInTheDocument();
    });

    // Delete
    fireEvent.click(screen.getByRole('button', { name: /Excluir conta coach\.silva/i }));
    requestJsonMock.mockResolvedValueOnce({ status: 'ok', username: 'coach.silva' });
    fireEvent.click(screen.getByRole('button', { name: /Sim, excluir conta/i }));

    expect(await screen.findByText('Nenhuma conta de personal cadastrada')).toBeInTheDocument();
  });
});
