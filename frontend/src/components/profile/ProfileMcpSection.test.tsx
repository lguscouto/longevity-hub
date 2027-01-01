import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { requestJson } from '../../lib/api';
import { ProfileMcpSection, type McpStatusPayload } from './ProfileMcpSection';

vi.mock('../../lib/api', () => ({ requestJson: vi.fn() }));

const BASE_STATUS: McpStatusPayload = {
  enabled: true,
  read_only: false,
  updated_at: '2026-12-30T13:00:00+00:00',
  server_name: 'longevidade-hub',
  transport: 'stdio',
  version: '2.9.0',
  database_ready: true,
  read_tools_count: 38,
  write_tools_count: 4,
  total_tools_count: 42,
  resources_count: 5,
  prompts_count: 4,
  snippets: {
    antigravity: '{"mcpServers":{"longevidade-hub":{"command":"python"}}}',
    claude: '{"mcpServers":{"longevidade-hub":{"command":"python"}}}',
    hermes: '{"mcpServers":{"longevidade-hub":{"command":"python"}}}',
    codex: '[mcp_servers.longevidade-hub]\ncommand = "python"',
  },
};

describe('ProfileMcpSection', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('exibe estado ligado e permite desligar e religar o servidor MCP pelo toggle', async () => {
    const user = userEvent.setup();
    vi.mocked(requestJson).mockImplementation(async (url, init) => {
      if (url === '/api/mcp/status') return BASE_STATUS;
      if (url === '/api/mcp/settings' && init?.method === 'PUT') {
        const body = JSON.parse(String(init.body));
        return { ...BASE_STATUS, ...body };
      }
      throw new Error(`Unexpected request: ${url}`);
    });

    render(<ProfileMcpSection timeZone="America/Sao_Paulo" />);

    const mainSwitch = await screen.findByRole('switch', {
      name: 'Ligar ou desligar servidor MCP local',
    });
    expect(mainSwitch).toHaveAttribute('aria-checked', 'true');
    expect(screen.getByText('Ligado')).toBeVisible();
    expect(screen.getByText(/42 \(38 leitura · 4 escrita\)/)).toBeVisible();

    await user.click(mainSwitch);

    expect(await screen.findByText('Desligado')).toBeVisible();
    expect(mainSwitch).toHaveAttribute('aria-checked', 'false');
    expect(requestJson).toHaveBeenCalledWith(
      '/api/mcp/settings',
      expect.objectContaining({
        method: 'PUT',
        body: JSON.stringify({ enabled: false }),
      }),
    );
  });

  it('alterna modo somente leitura e exibe snippets para Antigravity/Codex', async () => {
    const user = userEvent.setup();
    vi.mocked(requestJson).mockImplementation(async (url, init) => {
      if (url === '/api/mcp/status') return BASE_STATUS;
      if (url === '/api/mcp/settings' && init?.method === 'PUT') {
        return {
          ...BASE_STATUS,
          read_only: true,
          write_tools_count: 0,
          total_tools_count: 38,
        };
      }
      throw new Error(`Unexpected request: ${url}`);
    });

    render(<ProfileMcpSection timeZone="America/Sao_Paulo" />);

    const readOnlySwitch = await screen.findByRole('switch', {
      name: 'Modo somente leitura do servidor MCP',
    });
    expect(readOnlySwitch).toHaveAttribute('aria-checked', 'false');

    await user.click(readOnlySwitch);
    expect(await screen.findByText(/38 \(38 leitura · somente leitura\)/)).toBeVisible();
    expect(readOnlySwitch).toHaveAttribute('aria-checked', 'true');

    await user.click(screen.getByRole('button', { name: /Configuração para agentes/i }));
    expect(screen.getByText(/"mcpServers"/)).toBeVisible();

    await user.click(screen.getByRole('button', { name: 'Codex (TOML)' }));
    expect(screen.getByText(/\[mcp_servers\.longevidade-hub\]/)).toBeVisible();
  });

  it('exibe erro amigável quando a consulta inicial falha', async () => {
    vi.mocked(requestJson).mockRejectedValueOnce(new Error('Falha de rede'));

    render(<ProfileMcpSection timeZone="America/Sao_Paulo" />);

    expect(
      await screen.findByText('Não foi possível consultar o estado do servidor MCP.'),
    ).toBeVisible();
    expect(screen.getByRole('button', { name: 'Tentar novamente' })).toBeVisible();
  });
});
