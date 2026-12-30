# Neofuturista · Painel do atleta

Em **Hoje**, escolha **Neofuturista** no seletor **Modelo**. No celular, o Hub 3.0 apresenta o seletor em **Opções do painel**. O endereço `#neofuturista` abre o painel diretamente. O botão **Hub** volta ao modelo anterior de Hoje. O seletor no topo permite escolher outro modelo. A troca de tema vale para a página aberta.

## Origem e cálculos

Todas as seções usam a mesma regra de origem. Força vem do Hevy. Corrida, caminhada e cardio vêm do relógio via Zepp, inclusive esteira, ciclismo, natação, elíptico e HIIT. O filtro é aplicado antes dos totais, gráficos e calendário.

- Visão geral. O dia civil usa o fuso do perfil. O progresso usa a meta de passos resolvida pelo Hub. Sono e prontidão usam as respostas de `dashboard/day` e `dashboard/series`. Carga é o valor diário de `metrics`, com anel relativo ao limite superior registrado quando disponível. Os gráficos cobrem 14 dias.
- Mapa muscular. Conta séries estruturadas por alvo principal do catálogo nos últimos sete dias, incluindo hoje. O volume é a soma de peso em kg × repetições. As faixas de cor representam zero, até um terço, até dois terços e acima de dois terços do maior total registrado. Exercícios sem vínculo são agrupados em Sem classificação. A escala descreve exposição ao treino, sem estimativa de fadiga.
- Estatísticas. A janela começa em 12 semanas e inclui hoje. As opções são 7, 28, 84 dias e 12 meses civis. Cada registro é uma sessão. O volume semanal e a rosca usam minutos, agrupados por modalidade. As semanas começam na segunda-feira. O mapa anual utiliza 365 dias. A distribuição cardíaca soma segundos das sessões com cinco zonas e divide pelo tempo total nessas zonas.
- Conexões. Cada registro ocupa um ponto. Os pontos da mesma semana são ligados entre si. Os três círculos de orientação acompanham a rotação da esfera. Arraste para girar, use Reposicionar para mover a câmera e Restaurar câmera para voltar ao início. A preferência de movimento reduzido desativa a rotação automática inicial.
- Evolução. A corrida usa minutos por quilômetro e o ciclismo usa quilômetros por hora. A média móvel cobre três sessões válidas consecutivas. A dispersão exige frequência cardíaca média, distância e duração válidas.
- Calendário. As consultas cobrem as datas visíveis. No celular, as atividades aparecem agrupadas por dia. A fonte atual registra sessões realizadas e não fornece planejamento.
- Integrações. A consulta de status usa a última sincronização bem-sucedida por origem. A configuração é feita nas telas do Hub.

## Recursos locais

O modelo original em [model.ts](../frontend/src/components/neofuturista/model.ts) usa seções transversais interpoladas para a cabeça, tronco, braços, mãos e pernas. Cada região muscular é identificada pelos triângulos da superfície. [Anatomy.tsx](../frontend/src/components/neofuturista/Anatomy.tsx) controla a rotação por arraste, o seletor de ângulo, a iluminação e a seleção por interseção com a malha no Three.js. É uma representação esportiva estilizada. As formas e o mapeamento foram criados para o Hub, sem malha externa. As fontes Inter e Source Serif 4 são distribuídas pelos pacotes Fontsource Variable com licenças OFL. Three.js usa licença MIT.

A [paisagem](../frontend/src/components/neofuturista/dunas.webp) foi criada com a ferramenta integrada ImageGen e convertida para WebP. Prompt utilizado

> Photorealistic ultra wide panoramic desert photograph, vast rolling Sahara dunes at dusk, orange sun low at 70% horizontal in a glowing peach haze, subtle dusty mauve sky, sweeping sharp diagonal dune crests, fine rippled sand, warm copper light and deep plum shadows, dark left third, dramatic cinematic editorial photography, no people, objects, text or graphics.

## Validação

O [teste de navegador](../frontend/e2e/neofuturista.spec.ts) usa respostas sintéticas e gera capturas em `frontend/test-results/neo/` para 375, 1280, 1440 e 1920 px nos dois temas. A comparação usa as capturas compare-0 a compare-5 com 48 sessões sintéticas e os quadros do vídeo em 00:01,7, 00:08,4, 00:15,3, 00:19,4, 00:25,2 e 00:34,5. O [comparativo local](../test-results/neo-comparativo.jpg) mostra a gravação à esquerda e o painel à direita. Os testes verificam a seleção direta de músculo, de setor da rosca e de sessão no Canvas 2D. O painel usa composição própria e os gráficos variam com os registros. Execute `npm run test:e2e -- neofuturista --project=chromium` a partir de `frontend`.
