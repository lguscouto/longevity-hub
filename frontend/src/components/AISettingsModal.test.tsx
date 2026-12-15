import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import React from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AISettingsModal } from './AISettingsModal'
import { ThemeProvider } from '../context/ThemeContext'
import { requestJson } from '../lib/api'

vi.mock('../lib/api', async () => {
  const actual = await vi.importActual<typeof import('../lib/api')>('../lib/api')
  return {
    ...actual,
    requestJson: vi.fn(),
  }
})

const requestJsonMock = vi.mocked(requestJson)

function renderModal(props: React.ComponentProps<typeof AISettingsModal>) {
  return render(
    <ThemeProvider>
      <AISettingsModal {...props} />
    </ThemeProvider>,
  )
}

describe('AISettingsModal privacy and key-vault settings', () => {
  afterEach(() => {
    requestJsonMock.mockReset()
  })

  it('loads the saved privacy mode, labels configured keys as Windows vault entries, and posts privacy_mode on save', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    const onRefreshSettings = vi.fn()

    requestJsonMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input)
      if (path === '/api/ai/settings' && init?.method === 'POST') return { status: 'ok' }
      if (path === '/api/ai/settings') {
        return {
          active_provider: 'openrouter',
          selected_model: 'deepseek/deepseek-v4-flash-0731',
          privacy_mode: 'full',
          has_openrouter_key: true,
          openrouter_api_key_masked: 'FAKE_MASKED_OPENROUTER_KEY_FOR_TESTS',
        }
      }
      throw new Error(`Unexpected request in test: ${path}`)
    })

    renderModal({ isOpen: true, onClose, onRefreshSettings })

    const privacySelect = await screen.findByRole('combobox', { name: /modo de privacidade/i })
    await waitFor(() => {
      expect(privacySelect).toHaveValue('full')
    })
    expect(screen.getByText(/Cofre do Windows/i)).toBeInTheDocument()
    expect(screen.queryByText(/Salva no Banco/i)).not.toBeInTheDocument()

    await user.selectOptions(privacySelect, 'minimal')
    await user.click(screen.getByRole('button', { name: /salvar configurações/i }))

    await waitFor(() => {
      expect(onClose).toHaveBeenCalled()
    })

    const postCall = requestJsonMock.mock.calls.find(
      ([path, init]) => path === '/api/ai/settings' && init?.method === 'POST',
    )
    expect(postCall).toBeDefined()
    const body = JSON.parse(String(postCall?.[1]?.body))
    expect(body).toMatchObject({
      active_provider: 'openrouter',
      selected_model: 'deepseek/deepseek-v4-flash-0731',
      privacy_mode: 'minimal',
      openrouter_api_key: 'FAKE_MASKED_OPENROUTER_KEY_FOR_TESTS',
    })
  })

  it('defaults to minimal privacy and warns when the full context mode is selected', async () => {
    const user = userEvent.setup()

    requestJsonMock.mockImplementation(async (input: RequestInfo | URL) => {
      const path = String(input)
      if (path === '/api/ai/settings') {
        return {
          active_provider: 'openai',
          selected_model: 'gpt-4o-mini',
          has_openai_key: false,
        }
      }
      throw new Error(`Unexpected request in test: ${path}`)
    })

    renderModal({ isOpen: true, onClose: vi.fn() })

    const privacySelect = await screen.findByRole('combobox', { name: /modo de privacidade/i })
    expect(privacySelect).toHaveValue('minimal')
    expect(screen.getByText(/contexto automático omite nome e data de nascimento/i)).toBeInTheDocument()

    await user.selectOptions(privacySelect, 'full')

    expect(screen.getByRole('alert')).toHaveTextContent(/modo completo/i)
    expect(screen.getByRole('alert')).toHaveTextContent(/confira o que será enviado antes de continuar/i)
  })

  it('renders Aparência section and switches theme immediately when clicking Claro or Escuro', async () => {
    const user = userEvent.setup()

    requestJsonMock.mockImplementation(async (input: RequestInfo | URL) => {
      const path = String(input)
      if (path === '/api/ai/settings') {
        return { active_provider: 'openrouter', selected_model: 'deepseek/deepseek-v4-flash-0731' }
      }
      throw new Error(`Unexpected request in test: ${path}`)
    })

    renderModal({ isOpen: true, onClose: vi.fn() })

    await user.click(screen.getByRole('button', { name: 'Geral' }))
    expect(await screen.findByText('Aparência')).toBeInTheDocument()
    expect(screen.getByText(/Escolha o tema visual utilizado pelo Longevidade Hub/i)).toBeInTheDocument()

    const lightBtn = screen.getByRole('radio', { name: /Claro/i })
    const darkBtn = screen.getByRole('radio', { name: /Escuro/i })

    expect(darkBtn).toBeChecked()
    expect(lightBtn).not.toBeChecked()

    await user.click(lightBtn)

    expect(lightBtn).toBeChecked()
    expect(darkBtn).not.toBeChecked()
    expect(document.documentElement.classList.contains('light')).toBe(true)
  })

  it('dynamically switches models and focuses active provider API key when clicking OpenAI', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()

    requestJsonMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input)
      if (path === '/api/ai/settings' && init?.method === 'POST') return { status: 'ok' }
      if (path === '/api/ai/settings') {
        return {
          active_provider: 'openrouter',
          selected_model: 'deepseek/deepseek-v4-flash-0731',
          privacy_mode: 'minimal',
          has_openrouter_key: true,
          openrouter_api_key_masked: 'sk-or-v1-fake-openrouter-key',
        }
      }
      throw new Error(`Unexpected request in test: ${path}`)
    })

    renderModal({ isOpen: true, onClose })

    // Initially OpenRouter is active
    expect(await screen.findByText('Ativo: OpenRouter')).toBeInTheDocument()
    const modelSelect = screen.getByRole('combobox', { name: /modelo de ia selecionado/i })
    expect(modelSelect).toHaveValue('deepseek/deepseek-v4-flash-0731')

    // Click OpenAI provider button
    const openaiBtn = screen.getByRole('button', { name: /openai/i })
    await user.click(openaiBtn)

    // Now active provider is OpenAI
    expect(screen.getByText('Ativo: OpenAI')).toBeInTheDocument()
    expect(modelSelect).toHaveValue('gpt-4o')
    expect(screen.getByText('Chave API — OpenAI (Provedor Selecionado)')).toBeInTheDocument()

    // Fill in OpenAI key
    const openaiInput = screen.getByLabelText(/chave api openai/i)
    await user.type(openaiInput, 'sk-proj-my-openai-key')

    // Save settings
    await user.click(screen.getByRole('button', { name: /salvar configurações/i }))

    await waitFor(() => {
      expect(onClose).toHaveBeenCalled()
    })

    const postCall = requestJsonMock.mock.calls.find(
      ([path, init]) => path === '/api/ai/settings' && init?.method === 'POST',
    )
    expect(postCall).toBeDefined()
    const body = JSON.parse(String(postCall?.[1]?.body))
    expect(body).toMatchObject({
      active_provider: 'openai',
      selected_model: 'gpt-4o',
      openai_api_key: 'sk-proj-my-openai-key',
      openrouter_api_key: 'sk-or-v1-fake-openrouter-key',
    })
  })

  it('renders Sincronizar tudo button in integrations tab and triggers onSyncZeppFull', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    const onSyncZeppFull = vi.fn()

    requestJsonMock.mockImplementation(async (input: RequestInfo | URL) => {
      const path = String(input)
      if (path === '/api/ai/settings') {
        return {
          active_provider: 'openrouter',
          selected_model: 'deepseek/deepseek-v4-flash-0731',
          privacy_mode: 'minimal',
        }
      }
      if (path === '/api/workouts/hevy/status') {
        return { is_configured: false }
      }
      throw new Error(`Unexpected request in test: ${path}`)
    })

    renderModal({
      isOpen: true,
      onClose,
      onSyncZeppFull,
      isSyncingZepp: false,
    })

    // Navigate to Integrações tab
    const integrationsTabBtn = screen.getByRole('button', { name: /integrações/i })
    await user.click(integrationsTabBtn)

    // Check Zepp section and Full Sync button
    expect(screen.getByText('Zepp / Amazfit')).toBeInTheDocument()
    expect(screen.getByText(/Reimportação Histórica Total/i)).toBeInTheDocument()

    const fullSyncBtn = screen.getByRole('button', { name: /sincronizar tudo/i })
    expect(fullSyncBtn).toBeEnabled()

    await user.click(fullSyncBtn)
    expect(onSyncZeppFull).toHaveBeenCalledTimes(1)
  })

  it('disables Sincronizar tudo button when isSyncingZepp is true', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    const onSyncZeppFull = vi.fn()

    requestJsonMock.mockImplementation(async (input: RequestInfo | URL) => {
      const path = String(input)
      if (path === '/api/ai/settings') {
        return { active_provider: 'openrouter' }
      }
      if (path === '/api/workouts/hevy/status') {
        return { is_configured: false }
      }
      throw new Error(`Unexpected request in test: ${path}`)
    })

    renderModal({
      isOpen: true,
      onClose,
      onSyncZeppFull,
      isSyncingZepp: true,
    })

    // Navigate to Integrações tab
    const integrationsTabBtn = screen.getByRole('button', { name: /integrações/i })
    await user.click(integrationsTabBtn)

    const fullSyncBtn = screen.getByRole('button', { name: /sincronizando\.\.\./i })
    expect(fullSyncBtn).toBeDisabled()
  })

  it('renders Assistente de Onboarding button and triggers callback on click', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    const onOpenOnboarding = vi.fn()

    requestJsonMock.mockImplementation(async (input: RequestInfo | URL) => {
      const path = String(input)
      if (path === '/api/ai/settings') return { active_provider: 'openrouter' }
      if (path === '/api/workouts/hevy/status') return { is_configured: false }
      throw new Error(`Unexpected request in test: ${path}`)
    })

    renderModal({
      isOpen: true,
      onClose,
      onOpenOnboarding,
    })

    await user.click(screen.getByRole('button', { name: 'Geral' }))
    const onboardingBtn = screen.getByRole('button', { name: /assistente de onboarding/i })
    expect(onboardingBtn).toBeInTheDocument()

    await user.click(onboardingBtn)
    expect(onClose).toHaveBeenCalledTimes(1)
    expect(onOpenOnboarding).toHaveBeenCalledTimes(1)
  })
})


