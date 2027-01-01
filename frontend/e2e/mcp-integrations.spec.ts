import { test, expect } from '@playwright/test'
import path from 'node:path'

for (const theme of ['dark', 'light'] as const) {
  for (const width of [375, 1280]) {
    test(`seção MCP em #integrations (${width}px, tema ${theme})`, async ({ page }) => {
      let enabled = true
      let readOnly = false
      let updatedAt: string | null = null

      const buildMcpPayload = () => {
        const writeCount = readOnly ? 0 : 4
        const roArg = readOnly ? ', "--read-only"' : ''
        return {
          enabled,
          read_only: readOnly,
          updated_at: updatedAt,
          server_name: 'longevidade-hub',
          transport: 'stdio',
          version: '2.9.0',
          database_ready: true,
          read_tools_count: 38,
          write_tools_count: writeCount,
          total_tools_count: 38 + writeCount,
          resources_count: 5,
          prompts_count: 4,
          snippets: {
            antigravity: `{"mcpServers":{"longevidade-hub":{"command":"python","args":["-m","longevidade.mcp"${roArg}]}}}`,
            claude: `{"mcpServers":{"longevidade-hub":{"command":"python","args":["-m","longevidade.mcp"${roArg}]}}}`,
            hermes: `{"mcpServers":{"longevidade-hub":{"command":"python","args":["-m","longevidade.mcp"${roArg}]}}}`,
            codex: `[mcp_servers.longevidade-hub]\ncommand = "python"\nargs = ["-m", "longevidade.mcp"${roArg}]`,
          },
        }
      }

      await page.setViewportSize({ width, height: 900 })
      await page.addInitScript((value) => localStorage.setItem('longevity-hub-theme', value), theme)

      await page.route('**/api/**', async (route) => {
        const reqPath = new URL(route.request().url()).pathname
        if (reqPath === '/api/owner/session') return route.fulfill({ json: { authenticated: true } })
        if (reqPath === '/api/profile') {
          return route.fulfill({
            json: {
              name: 'Usuário Teste',
              onboarding_completed: true,
              timezone: 'America/Sao_Paulo',
              google_connected: true,
            },
          })
        }
        if (reqPath === '/api/google-health/status') {
          return route.fulfill({ json: { connected: true, token_valid: true, scopes: { sleep: true } } })
        }
        if (reqPath === '/api/metrics/sync/status') {
          return route.fulfill({
            json: {
              last_status: 'success',
              sources: {
                zepp: { status: 'success', latest_data: '2026-12-29' },
                google_health: { status: 'success', latest_data: '2026-12-29' },
                hevy: { status: 'success', latest_data: '2026-12-29' },
              },
            },
          })
        }
        if (reqPath === '/api/mcp/status') {
          return route.fulfill({ json: buildMcpPayload() })
        }
        if (reqPath === '/api/mcp/settings' && route.request().method() === 'PUT') {
          const body = route.request().postDataJSON() as { enabled?: boolean; read_only?: boolean }
          if (typeof body.enabled === 'boolean') enabled = body.enabled
          if (typeof body.read_only === 'boolean') readOnly = body.read_only
          updatedAt = '2026-12-30T13:15:00+00:00'
          return route.fulfill({ json: buildMcpPayload() })
        }
        if (reqPath === '/api/daily-guidance') {
          return route.fulfill({
            json: { state: 'insufficient_data', label: 'unavailable', confidence: 'unavailable', factors: [], limitations: [] },
          })
        }
        if (reqPath === '/api/quality/daily') return route.fulfill({ json: { confidence: 'unavailable' } })
        return route.fulfill({ json: [] })
      })

      await page.goto('/#integrations')
      const mcpSection = page.getByRole('region', { name: 'Servidor MCP Local para agentes de IA' })
      await expect(mcpSection).toBeVisible()
      await expect(mcpSection.getByText('MCP Ligado')).toBeVisible()

      const mainSwitch = mcpSection.getByRole('switch', { name: 'Ligar ou desligar servidor MCP local' })
      await expect(mainSwitch).toHaveAttribute('aria-checked', 'true')

      // Desliga MCP
      await mainSwitch.click()
      await expect(mainSwitch).toHaveAttribute('aria-checked', 'false')
      await expect(mcpSection.getByText('MCP Desligado')).toBeVisible()
      await expect(mcpSection.getByText(/bloqueadas imediatamente/i)).toBeVisible()

      // Religa MCP e ativa somente leitura
      await mainSwitch.click()
      await expect(mainSwitch).toHaveAttribute('aria-checked', 'true')

      const roSwitch = mcpSection.getByRole('switch', { name: 'Modo somente leitura do servidor MCP' })
      await roSwitch.click()
      await expect(roSwitch).toHaveAttribute('aria-checked', 'true')
      await expect(mcpSection.getByText(/38 \(38 leitura · somente leitura\)/)).toBeVisible()

      // Expande configuração e alterna para Codex TOML
      await mcpSection.getByRole('button', { name: /Configuração para agentes/i }).click()
      await mcpSection.getByRole('button', { name: 'Codex (TOML)' }).click()
      await expect(mcpSection.locator('pre')).toContainText('--read-only')

      // Sem overflow horizontal
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(true)

      if (process.env.MCP_SCREENSHOT_DIR) {
        await mcpSection.scrollIntoViewIfNeeded()
        await mcpSection.screenshot({
          path: path.join(process.env.MCP_SCREENSHOT_DIR, `mcp-${theme}-${width}.png`),
        })
      }
    })
  }
}
