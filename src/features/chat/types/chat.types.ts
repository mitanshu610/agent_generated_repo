export type MessageRole = 'user' | 'assistant' | 'system'

export type MessageStatus = 'pending' | 'streaming' | 'complete' | 'error'

export interface ChatMessage {
  id: string
  conversationId: string
  role: MessageRole
  content: string
  status: MessageStatus
  createdAt: number
  updatedAt: number
  metadata?: {
    model?: string
    tokenUsage?: TokenUsage
    sources?: Source[]
    thinkingContent?: string
  }
}

export interface TokenUsage {
  promptTokens: number
  completionTokens: number
  totalTokens: number
}

export interface Source {
  title: string
  url: string
  snippet?: string
}

export interface Conversation {
  id: string
  title: string
  createdAt: number
  updatedAt: number
  messageCount: number
  lastMessage?: string
}

export interface ChatState {
  conversations: Conversation[]
  activeConversationId: string | null
  messages: ChatMessage[]
  isStreaming: boolean
  error: string | null
}

export interface SendMessageRequest {
  conversationId?: string
  content: string
  model?: string
}

export interface SendMessageResponse {
  conversationId: string
  messageId: string
}

export interface StreamChunk {
  type: 'content' | 'thinking' | 'done' | 'error'
  content?: string
  tokenUsage?: TokenUsage
  error?: string
}
