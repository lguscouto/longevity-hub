import { render, screen } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { requestJson } from '../../lib/api'
import { ProfileIntegrationsSection } from './ProfileIntegrationsSection'
import type { ProfileData } from './ProfileTypes'

vi.mock('../../lib/api', () => ({ requestJson: vi.fn() }))

describe('Estado por fonte', () => {
  it.each([
    [{ connected: false, reauthentication_required: true }, /Credencial expirada/],
    [{ connected: false, token_valid: true, scopes: { sleep: false } }, /Permissão insuficiente/],
    [{ connected: false }, /Conta desconectada/],
    [{ connected: true, scopes: { sleep: true, activity: false } }, /Consentimento parcial/],
  ] as const)('diferencia o acesso %o do resultado global', async (access, message) => {
    vi.mocked(requestJson).mockImplementation(async url => String(url).includes('google-health') ? access : {
      last_status: 'success',
      sources: {
        zepp: { status: 'partial', latest_data: '2026-09-24' },
        google_health: { status: 'no_new_data' },
        hevy: { status: 'error', recovery: 'retry' },
      },
    })
    render(<ProfileIntegrationsSection profile={{ google_connected: true } as ProfileData} />)
    expect(await screen.findByText(message)).toBeVisible()
    expect(screen.getByText('Sincronização global · Concluída')).toBeVisible()
    for (const label of ['Parcial', 'Sem dados novos', 'Falhou', '24/09/2026']) {
      expect(screen.getByText(label)).toBeVisible()
    }
  })
})
