const { readFileSync } = require('node:fs')
const { performance } = require('node:perf_hooks')

const [handoffPath, playwrightPath, samplesArg, channel] = process.argv.slice(2)
const { chromium } = require(playwrightPath)
const { url, referenceDay, expectedSteps, cookie } = JSON.parse(readFileSync(handoffPath, 'utf8'))
const sampleCount = Number(samplesArg)
const viewports = [
  { width: 1280, height: 800 },
  { width: 375, height: 667 },
]

async function measure(browser, viewport) {
  const context = await browser.newContext({
    viewport,
    locale: 'pt-BR',
    timezoneId: 'America/Sao_Paulo',
    serviceWorkers: 'block',
  })
  try {
    await context.addCookies([{ ...cookie, url }])
    let externalRequests = 0
    await context.route('**/*', (route) => {
      if (new URL(route.request().url()).origin === url) return route.continue()
      externalRequests += 1
      return route.abort()
    })
    const page = await context.newPage()
    await page.clock.setFixedTime(new Date(referenceDay + 'T15:00:00Z'))

    const apiPaths = []
    page.on('request', (request) => {
      const requestUrl = new URL(request.url())
      if (requestUrl.origin === url && requestUrl.pathname.startsWith('/api/')) {
        apiPaths.push(requestUrl.pathname)
      }
    })
    const start = performance.now()
    await page.goto(url, { waitUntil: 'commit', timeout: 20_000 })
    const steps = new Intl.NumberFormat('pt-BR').format(expectedSteps)
    await page.getByText(steps, { exact: true }).first().waitFor({ state: 'visible', timeout: 20_000 })
    return {
      first_data_ms: Math.round(performance.now() - start),
      api_requests_before_first_data: apiPaths.length,
      api_paths_before_first_data: [...apiPaths].sort(),
      external_requests_blocked: externalRequests,
    }
  } finally {
    await context.close()
  }
}

async function main() {
  const browser = await chromium.launch(channel ? { channel } : {})
  try {
    const measurements = []
    for (const viewport of viewports) {
      const samples = []
      for (let index = 0; index < sampleCount; index += 1) {
        samples.push(await measure(browser, viewport))
      }
      measurements.push({ viewport, samples })
    }
    process.stdout.write(JSON.stringify({
      browser: browser.version(),
      reference_day: referenceDay,
      measurements,
    }, null, 2) + '\n')
  } finally {
    await browser.close()
  }
}

main().catch((error) => {
  process.stderr.write(error.message + '\n')
  process.exitCode = 1
})
