import { apiClient } from '@/lib/api-client'
import { env } from '@/config/env'
import type {
  Conversation,
  ChatMessage,
  SendMessageRequest,
  SendMessageResponse,
  StreamChunk,
} from '../types/chat.types'

const CHAT_BASE_URL = '/v1.0/chat'

export const chatApi = {
  // Conversations
  getConversations: async (): Promise<Conversation[]> => {
    const response = await apiClient.get(`${CHAT_BASE_URL}/conversations`)
    return response.data.data
  },

  getConversation: async (id: string): Promise<Conversation> => {
    const response = await apiClient.get(`${CHAT_BASE_URL}/conversations/${id}`)
    return response.data.data
  },

  createConversation: async (title?: string): Promise<Conversation> => {
    const response = await apiClient.post(`${CHAT_BASE_URL}/conversations`, { title })
    return response.data.data
  },

  deleteConversation: async (id: string): Promise<void> => {
    await apiClient.delete(`${CHAT_BASE_URL}/conversations/${id}`)
  },

  updateConversationTitle: async (id: string, title: string): Promise<Conversation> => {
    const response = await apiClient.patch(`${CHAT_BASE_URL}/conversations/${id}`, { title })
    return response.data.data
  },

  // Messages
  getMessages: async (conversationId: string): Promise<ChatMessage[]> => {
    const response = await apiClient.get(
      `${CHAT_BASE_URL}/conversations/${conversationId}/messages`
    )
    return response.data.data
  },

  sendMessage: async (request: SendMessageRequest): Promise<SendMessageResponse> => {
    const response = await apiClient.post(`${CHAT_BASE_URL}/messages`, request)
    return response.data.data
  },

  // Streaming
  streamMessage: async function* (
    request: SendMessageRequest
  ): AsyncGenerator<StreamChunk> {
    const response = await fetch(`${env.VITE_API_URL}${CHAT_BASE_URL}/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${localStorage.getItem('token') || ''}`,
      },
      body: JSON.stringify(request),
    })

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const reader = response.body?.getReader()
    if (!reader) throw new Error('No reader available')

    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6)
          if (data === '[DONE]') {
            yield { type: 'done' }
            return
          }
          try {
            yield JSON.parse(data) as StreamChunk
          } catch {
            // Skip invalid JSON
          }
        }
      }
    }
  },
}
