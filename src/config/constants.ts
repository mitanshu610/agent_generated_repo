export const APP_NAME = 'Market Analyst'

export const API_ENDPOINTS = {
  CHAT: '/v1.0/chat',
  AUTH: '/v1.0/auth',
  MARKET_ANALYSIS: '/v1.0/market-analysis',
} as const

export const CHAT_CONFIG = {
  MAX_MESSAGE_LENGTH: 10000,
  DEFAULT_MODEL: 'gpt-4o',
  MODELS: [
    { id: 'gpt-4o', name: 'GPT-4o' },
    { id: 'gpt-4o-mini', name: 'GPT-4o Mini' },
    { id: 'claude-3-opus', name: 'Claude 3 Opus' },
    { id: 'claude-3-sonnet', name: 'Claude 3 Sonnet' },
  ],
} as const

export const UI_CONFIG = {
  SIDEBAR_WIDTH: 280,
  HEADER_HEIGHT: 64,
  MAX_CONTENT_WIDTH: 768,
} as const

export const STORAGE_KEYS = {
  TOKEN: 'token',
  THEME: 'theme',
  CHAT_STORAGE: 'chat-storage',
  PREFERENCES: 'preferences',
} as const
