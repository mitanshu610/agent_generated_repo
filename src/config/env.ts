import { z } from 'zod'

const envSchema = z.object({
  VITE_API_URL: z.string().url().default('http://localhost:8000'),
  VITE_APP_NAME: z.string().default('Market Analyst'),
  VITE_SENTRY_DSN: z.string().optional(),
  VITE_ENABLE_ANALYTICS: z.coerce.boolean().default(false),
})

function validateEnv() {
  const parsed = envSchema.safeParse({
    VITE_API_URL: import.meta.env.VITE_API_URL,
    VITE_APP_NAME: import.meta.env.VITE_APP_NAME,
    VITE_SENTRY_DSN: import.meta.env.VITE_SENTRY_DSN,
    VITE_ENABLE_ANALYTICS: import.meta.env.VITE_ENABLE_ANALYTICS,
  })

  if (!parsed.success) {
    console.error('Invalid environment variables:', parsed.error.flatten().fieldErrors)
    // Return defaults instead of throwing
    return {
      VITE_API_URL: 'http://localhost:8000',
      VITE_APP_NAME: 'Market Analyst',
      VITE_SENTRY_DSN: undefined,
      VITE_ENABLE_ANALYTICS: false,
    }
  }

  return parsed.data
}

export const env = validateEnv()
