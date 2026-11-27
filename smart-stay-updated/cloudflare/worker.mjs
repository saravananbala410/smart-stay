import { Container, getContainer } from '@cloudflare/containers'

const PASSTHROUGH = [
  'UPI_ID', 'RESEND_API_KEY', 'EMAIL_FROM', 'SMTP_HOST', 'SMTP_PORT', 'SMTP_EMAIL',
  'SMTP_PASSWORD', 'TWILIO_SID', 'TWILIO_TOKEN', 'TWILIO_FROM', 'TWILIO_WHATSAPP_FROM',
]

export class SmartStayContainer extends Container {
  defaultPort = 8000
  pingEndpoint = '/health'
  sleepAfter = '15m'
  enableInternet = true

  constructor(ctx, env) {
    super(ctx, env)
    this.envVars = {
      ...Object.fromEntries(PASSTHROUGH.filter(name => env[name]).map(name => [name, env[name]])),
      DATABASE_URL: env.DATABASE_URL || '',
      SECRET_KEY: env.SECRET_KEY || '',
      FRONTEND_PUBLIC_URL: env.FRONTEND_PUBLIC_URL || '',
      FRONTEND_URL: env.FRONTEND_PUBLIC_URL || '',
      UPLOAD_STORAGE: 'database',
    }
  }
}

export default {
  async fetch(request, env) {
    if (!/^postgres(?:ql)?:\/\//.test(env.DATABASE_URL || '') ||
      (env.SECRET_KEY?.length || 0) < 32 || !env.FRONTEND_PUBLIC_URL?.startsWith('https://')) {
      return new Response('Smart Stay deployment is awaiting database and URL configuration.', {
        status: 503, headers: { 'Cache-Control': 'no-store' },
      })
    }

    const headers = new Headers(request.headers)
    headers.delete('cf-container-target-port')
    const response = await getContainer(env.SMART_STAY, 'app').fetch(new Request(request, { headers, redirect: 'manual' }))
    const location = response.headers.get('Location')
    if (location && /^http:\/\//.test(location)) {
      const url = new URL(location)
      const original = new URL(request.url)
      if (url.hostname === original.hostname || url.hostname === 'container') {
        const headers = new Headers(response.headers)
        headers.set('Location', url.pathname + url.search + url.hash)
        return new Response(response.body, { status: response.status, headers })
      }
    }
    return response
  },
}
