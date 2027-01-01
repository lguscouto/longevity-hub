import React from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { OwnerAccess } from './OwnerAccess'
import { ThemeProvider } from '../context/ThemeContext'
import { requestJson } from '../lib/api'

vi.mock('../App', () => ({
  default: (props: { publicUrl?: string | null }) => (
    <div>Painel renderizado{props.publicUrl ? ` (${props.publicUrl})` : ''}</div>
  ),
}))
vi.mock('../lib/api', () => ({ requestJson: vi.fn() }))

describe('OwnerAccess', () => {
  beforeEach(() => {
    window.location.hash = ''
    localStorage.clear()
    vi.mocked(requestJson).mockReset()
  })
  afterEach(() => vi.useRealTimers())

  it('requires owner login before rendering the main panel', async () => {
    vi.mocked(requestJson).mockRejectedValueOnce(new Error('not authenticated')).mockResolvedValueOnce({ authenticated: true })
    render(<OwnerAccess />)
    expect(await screen.findByLabelText('Senha')).toBeInTheDocument()
    expect(screen.queryByText('Painel renderizado')).not.toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Usuário'), { target: { value: 'owner' } })
    fireEvent.change(screen.getByLabelText('Senha'), { target: { value: 'senha-de-teste' } })
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }))
    expect(await screen.findByText('Painel renderizado')).toBeInTheDocument()
    expect(vi.mocked(requestJson).mock.calls[1]?.[1]?.body).toBe(JSON.stringify({ username: 'owner', password: 'senha-de-teste' }))
  })

  it('permits the separate trainer entry without an owner session', async () => {
    window.location.hash = '#personal'
    vi.mocked(requestJson).mockRejectedValue(new Error('not authenticated'))
    render(<OwnerAccess />)
    expect(await screen.findByText('Painel renderizado')).toBeInTheDocument()
    expect(screen.queryByLabelText('Senha')).not.toBeInTheDocument()
  })

  it('hides the panel when a previously valid session expires', async () => {
    vi.useFakeTimers()
    vi.mocked(requestJson).mockResolvedValueOnce({ authenticated: true }).mockRejectedValue(new Error('expired'))
    render(<OwnerAccess />)
    await act(async () => { await Promise.resolve() })
    expect(screen.getByText('Painel renderizado')).toBeInTheDocument()
    await act(async () => { vi.advanceTimersByTime(60_000); await Promise.resolve() })
    expect(screen.queryByText('Painel renderizado')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Senha')).toBeInTheDocument()
  })

  it('toggles password visibility, shows login errors, and supports theme switching', async () => {
    vi.mocked(requestJson)
      .mockRejectedValueOnce(new Error('not authenticated'))
      .mockRejectedValueOnce(new Error('Usuário ou senha incorretos.'))

    render(
      <ThemeProvider>
        <OwnerAccess />
      </ThemeProvider>,
    )

    const passwordInput = await screen.findByLabelText('Senha')
    expect(passwordInput).toHaveAttribute('type', 'password')

    fireEvent.click(screen.getByRole('button', { name: 'Exibir senha' }))
    expect(passwordInput).toHaveAttribute('type', 'text')

    fireEvent.click(screen.getByRole('button', { name: 'Ocultar senha' }))
    expect(passwordInput).toHaveAttribute('type', 'password')

    fireEvent.change(screen.getByLabelText('Usuário'), { target: { value: 'owner' } })
    fireEvent.change(passwordInput, { target: { value: 'errada' } })
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Usuário ou senha incorretos.')

    fireEvent.change(passwordInput, { target: { value: 'outra' } })
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()

    const themeBtn = screen.getByRole('button', { name: 'Alternar para tema claro' })
    fireEvent.click(themeBtn)
    expect(screen.getByRole('button', { name: 'Alternar para tema escuro' })).toBeInTheDocument()

    const personalLinks = screen.getAllByRole('link', { name: /portal do personal/i })
    expect(personalLinks.length).toBeGreaterThanOrEqual(1)
    for (const link of personalLinks) {
      expect(link).toHaveAttribute('href', '#personal')
    }

    const bgAnimation = screen.getByTestId('login-background-animation')
    expect(bgAnimation).toHaveAttribute('aria-hidden', 'true')
    expect(bgAnimation.className).toContain('pointer-events-none')
    expect(bgAnimation.querySelector('.right-0')).toBeInTheDocument()
  })

  it('forwards public_url from session to App without blocking HTTP hosts', async () => {
    vi.mocked(requestJson).mockResolvedValueOnce({
      authenticated: true,
      username: 'owner',
      public_url: 'http://longevidade.local:8887',
    })
    render(<OwnerAccess />)
    expect(await screen.findByText('Painel renderizado (http://longevidade.local:8887)')).toBeInTheDocument()
    expect(screen.queryByText(/acesso remoto exige https/i)).not.toBeInTheDocument()
  })

  it('shows 4-digit PIN guidance and submits PIN login on remote hosts', async () => {
    vi.mocked(requestJson)
      .mockRejectedValueOnce(new Error('not authenticated'))
      .mockResolvedValueOnce({ authenticated: true, username: 'owner' })

    render(<OwnerAccess />)
    expect(await screen.findByText('Use sua senha ou o PIN de 4 dígitos cadastrado.')).toBeInTheDocument()
    expect(screen.queryByText(/funciona apenas no computador servidor/i)).not.toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Usuário'), { target: { value: 'owner' } })
    fireEvent.change(screen.getByLabelText('Senha'), { target: { value: '9271' } })
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByText('Painel renderizado')).toBeInTheDocument()
    expect(vi.mocked(requestJson).mock.calls[1]?.[1]?.body).toBe(JSON.stringify({ username: 'owner', password: '9271' }))
  })
})
