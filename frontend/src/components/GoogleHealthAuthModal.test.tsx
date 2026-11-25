import React from 'react'
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { GoogleHealthAuthModal } from './GoogleHealthAuthModal'
import { requestJson } from '../lib/api'

vi.mock('../lib/api', () => ({
  requestJson: vi.fn(),
  ApiError: class ApiError extends Error {
    status?: number
    constructor(message: string, status?: number) {
      super(message)
      this.status = status
    }
  },
}))

const requestJsonMock = vi.mocked(requestJson)

describe('GoogleHealthAuthModal', () => {
  let writeTextMock: ReturnType<typeof vi.fn>

  beforeEach(() => {
    vi.clearAllMocks()
    writeTextMock = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', {
      value: {
        writeText: writeTextMock,
      },
      writable: true,
      configurable: true,
    })
  })

  it('renders Google Cloud Console friendly link and URL when credentials are not configured', async () => {
    requestJsonMock.mockResolvedValueOnce({
      connected: false,
      authenticated: false,
      reauthentication_required: false,
      last_sync: null,
      authorized_scopes: [],
      last_error: null,
      has_client_id: false,
      client_id: null,
      has_client_secret: false,
      masked_client_id: null,
      token_path: 'token.json',
      has_token_file: false,
      token_expiry: null,
      api_version: 'v4',
      service: 'Google Health API',
      redirect_uri: 'http://127.0.0.1:8887/api/google-health/callback',
    })

    render(
      <GoogleHealthAuthModal
        isOpen={true}
        onClose={() => {}}
      />
    )

    await waitFor(() => {
      expect(screen.getByText('Conectar ao Google Health')).toBeInTheDocument()
    })

    // Check friendly credentials link and explicit URL
    const googleConsoleButton = screen.getByRole('link', { name: /Acessar Google Cloud Console/i })
    expect(googleConsoleButton).toBeInTheDocument()
    expect(googleConsoleButton).toHaveAttribute('href', 'https://console.cloud.google.com/apis/credentials')
    expect(googleConsoleButton).toHaveAttribute('target', '_blank')
    expect(googleConsoleButton).toHaveAttribute('rel', 'noopener noreferrer')

    const directUrlLink = screen.getByRole('link', { name: /https:\/\/console\.cloud\.google\.com\/apis\/credentials/i })
    expect(directUrlLink).toBeInTheDocument()
    expect(directUrlLink).toHaveAttribute('href', 'https://console.cloud.google.com/apis/credentials')

    // Check redirect URI and copy button
    expect(screen.getByText('http://127.0.0.1:8887/api/google-health/callback')).toBeInTheDocument()
    const copyButton = screen.getByRole('button', { name: /Copiar URI/i })
    expect(copyButton).toBeInTheDocument()

    fireEvent.click(copyButton)
    expect(writeTextMock).toHaveBeenCalledWith('http://127.0.0.1:8887/api/google-health/callback')
    expect(screen.getByText('Copiado!')).toBeInTheDocument()
  })

  it('allows user to input Client ID and Client Secret', async () => {
    requestJsonMock.mockResolvedValueOnce({
      connected: false,
      authenticated: false,
      reauthentication_required: false,
      last_sync: null,
      authorized_scopes: [],
      last_error: null,
      has_client_id: false,
      client_id: null,
      has_client_secret: false,
      masked_client_id: null,
      token_path: 'token.json',
      has_token_file: false,
      token_expiry: null,
      api_version: 'v4',
      service: 'Google Health API',
      redirect_uri: 'http://127.0.0.1:8887/api/google-health/callback',
    })

    render(
      <GoogleHealthAuthModal
        isOpen={true}
        onClose={() => {}}
      />
    )

    const user = userEvent.setup()
    const idInput = await screen.findByPlaceholderText(/Ex: 721724668570/i)
    const secretInput = screen.getByPlaceholderText(/Ex: GOCSPX-/i)

    await user.type(idInput, 'my-test-client-id.apps.googleusercontent.com')
    await user.type(secretInput, 'my-secret-value')

    expect(idInput).toHaveValue('my-test-client-id.apps.googleusercontent.com')
    expect(secretInput).toHaveValue('my-secret-value')
  })

  it('renders authorized scopes and partial consent notice when connected', async () => {
    requestJsonMock.mockResolvedValueOnce({
      connected: true,
      authenticated: true,
      token_valid: true,
      reauthentication_required: false,
      last_sync: '2026-09-24T10:00:00Z',
      authorized_scopes: [
        'https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly',
        'https://www.googleapis.com/auth/googlehealth.sleep.readonly',
      ],
      scopes: {
        activity: true,
        health_metrics: false,
        sleep: true,
        nutrition: false,
      },
      last_error: null,
      has_client_id: true,
      client_id: '721724668570.apps.googleusercontent.com',
      has_client_secret: true,
      masked_client_id: '72172466...rcontent.com',
      token_path: 'token.json',
      has_token_file: true,
      token_expiry: '2026-09-24T12:00:00Z',
      api_version: 'v4',
      service: 'Google Health API',
      redirect_uri: 'http://127.0.0.1:8887/api/google-health/callback',
    })

    render(
      <GoogleHealthAuthModal
        isOpen={true}
        onClose={() => {}}
      />
    )

    await waitFor(() => {
      expect(screen.getByText('Conectado e ativo')).toBeInTheDocument()
    })

    expect(screen.getByText(/Módulos Autorizados \(Consentimento\):/i)).toBeInTheDocument()
    expect(screen.getByText('Atividade Física: Autorizado')).toBeInTheDocument()
    expect(screen.getByText('Métricas Vitais: Não concedido')).toBeInTheDocument()
    expect(screen.getByText('Sono: Autorizado')).toBeInTheDocument()
    expect(screen.getByText(/Consentimento parcial: métricas de módulos não concedidos serão ignoradas\./i)).toBeInTheDocument()
  })

  it('ignores postMessage events from untrusted origins and accepts same-origin success messages', async () => {
    const baseStatus = {
      connected: false,
      authenticated: false,
      reauthentication_required: false,
      last_sync: null,
      authorized_scopes: [],
      last_error: null,
      has_client_id: true,
      client_id: '721724668570.apps.googleusercontent.com',
      has_client_secret: true,
      masked_client_id: '72172466...rcontent.com',
      token_path: 'token.json',
      has_token_file: false,
      token_expiry: null,
      api_version: 'v4',
      service: 'Google Health API',
      redirect_uri: 'http://127.0.0.1:8887/api/google-health/callback',
    }

    requestJsonMock
      .mockResolvedValueOnce(baseStatus)
      .mockResolvedValueOnce({ ...baseStatus, connected: true, authenticated: true })

    render(<GoogleHealthAuthModal isOpen={true} onClose={() => {}} />)

    await waitFor(() => {
      expect(screen.getByText('Desconectado')).toBeInTheDocument()
    })

    window.dispatchEvent(
      new MessageEvent('message', {
        origin: 'https://evil.example',
        data: { type: 'GOOGLE_AUTH_SUCCESS' },
      })
    )

    expect(screen.queryByText('Conta Google conectada com sucesso.')).not.toBeInTheDocument()
    expect(requestJsonMock).toHaveBeenCalledTimes(1)

    window.dispatchEvent(
      new MessageEvent('message', {
        origin: window.location.origin,
        data: { type: 'GOOGLE_AUTH_SUCCESS' },
      })
    )

    await waitFor(() => {
      expect(screen.getByText('Conta Google conectada com sucesso.')).toBeInTheDocument()
    })
    expect(requestJsonMock).toHaveBeenCalledTimes(2)
  })

  it('shows actionable Fitbit signup link on ACCOUNT_NOT_LINKED and consent guidance on MISSING_PERMISSIONS', async () => {
    requestJsonMock.mockResolvedValueOnce({
      connected: false,
      authenticated: false,
      reauthentication_required: false,
      last_sync: null,
      authorized_scopes: [],
      last_error: null,
      has_client_id: true,
      client_id: '721724668570.apps.googleusercontent.com',
      has_client_secret: true,
      masked_client_id: '72172466...rcontent.com',
      token_path: 'token.json',
      has_token_file: false,
      token_expiry: null,
      api_version: 'v4',
      service: 'Google Health API',
      redirect_uri: 'http://127.0.0.1:8887/api/google-health/callback',
    })

    render(<GoogleHealthAuthModal isOpen={true} onClose={() => {}} />)

    await waitFor(() => {
      expect(screen.getByText('Desconectado')).toBeInTheDocument()
    })

    window.dispatchEvent(
      new MessageEvent('message', {
        origin: window.location.origin,
        data: {
          type: 'GOOGLE_AUTH_ERROR',
          code: 'ACCOUNT_NOT_LINKED',
          error: 'Conta Google sem vínculo ativo no Google Health.',
        },
      })
    )

    const link = await screen.findByRole('link', { name: /Vincular conta no Fitbit \/ Google Health/i })
    expect(link).toHaveAttribute('href', 'https://fitbit.google.com/auth/signup')
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')

    window.dispatchEvent(
      new MessageEvent('message', {
        origin: window.location.origin,
        data: {
          type: 'GOOGLE_AUTH_ERROR',
          code: 'MISSING_PERMISSIONS',
          error: 'Nenhum escopo de saúde foi selecionado.',
        },
      })
    )

    await waitFor(() => {
      expect(screen.getByText(/marque ao menos uma caixa de seleção/i)).toBeInTheDocument()
    })
    expect(screen.queryByRole('link', { name: /Vincular conta no Fitbit \/ Google Health/i })).not.toBeInTheDocument()
  })

  it('renders optional nutrition scope badge when authorized', async () => {
    requestJsonMock.mockResolvedValueOnce({
      connected: true,
      authenticated: true,
      token_valid: true,
      reauthentication_required: false,
      last_sync: '2026-09-24T10:00:00Z',
      authorized_scopes: [
        'https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly',
        'https://www.googleapis.com/auth/googlehealth.health_metrics.readonly',
        'https://www.googleapis.com/auth/googlehealth.sleep.readonly',
        'https://www.googleapis.com/auth/googlehealth.nutrition_and_hydration.readonly',
      ],
      scopes: {
        activity: true,
        health_metrics: true,
        sleep: true,
        nutrition: true,
      },
      last_error: null,
      has_client_id: true,
      client_id: '721724668570.apps.googleusercontent.com',
      has_client_secret: true,
      masked_client_id: '72172466...rcontent.com',
      token_path: 'token.json',
      has_token_file: true,
      token_expiry: '2026-09-24T12:00:00Z',
      api_version: 'v4',
      service: 'Google Health API',
      redirect_uri: 'http://127.0.0.1:8887/api/google-health/callback',
    })

    render(<GoogleHealthAuthModal isOpen={true} onClose={() => {}} />)

    await waitFor(() => {
      expect(screen.getByText('Nutrição & Hidratação: Autorizado')).toBeInTheDocument()
    })
  })
})
