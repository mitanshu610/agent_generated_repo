import { useCallback, useRef } from 'react'
import { v4 as uuidv4 } from 'uuid'
import { useChatStore } from '../stores/chat.store'
import { chatApi } from '../api/chat.api'
import { useMessages, useCreateConversation } from '../api/chat.queries'
import type { ChatMessage } from '../types/chat.types'

interface UseChatOptions {
  conversationId?: string
  model?: string
  onError?: (error: Error) => void
}

export function useChat(options: UseChatOptions = {}) {
  const { conversationId, model = 'gpt-4o', onError } = options

  const abortControllerRef = useRef<AbortController | null>(null)

  const {
    messages,
    isStreaming,
    error,
    activeConversationId,
    addMessage,
    updateMessage,
    appendToMessage,
    setStreaming,
    setError,
    setActiveConversation,
    deleteMessage,
  } = useChatStore()

  const { data: historicalMessages } = useMessages(conversationId || '')
  const createConversation = useCreateConversation()

  const sendMessage = useCallback(
    async (content: string) => {
      if (!content.trim() || isStreaming) return

      setError(null)
      setStreaming(true)

      // Create user message
      const userMessage: ChatMessage = {
        id: uuidv4(),
        conversationId: conversationId || '',
        role: 'user',
        content: content.trim(),
        status: 'complete',
        createdAt: Date.now(),
        updatedAt: Date.now(),
      }
      addMessage(userMessage)

      // Create placeholder assistant message
      const assistantMessageId = uuidv4()
      const assistantMessage: ChatMessage = {
        id: assistantMessageId,
        conversationId: conversationId || '',
        role: 'assistant',
        content: '',
        status: 'streaming',
        createdAt: Date.now(),
        updatedAt: Date.now(),
        metadata: { model },
      }
      addMessage(assistantMessage)

      try {
        // Create new conversation if needed
        let targetConversationId = conversationId
        if (!targetConversationId) {
          const newConversation = await createConversation.mutateAsync(
            content.slice(0, 50)
          )
          targetConversationId = newConversation.id
          setActiveConversation(targetConversationId)
        }

        // Stream the response
        abortControllerRef.current = new AbortController()

        for await (const chunk of chatApi.streamMessage({
          conversationId: targetConversationId,
          content,
          model,
        })) {
          if (abortControllerRef.current?.signal.aborted) break

          switch (chunk.type) {
            case 'content':
              appendToMessage(assistantMessageId, chunk.content || '')
              break
            case 'thinking':
              updateMessage(assistantMessageId, {
                metadata: {
                  model,
                  thinkingContent:
                    (assistantMessage.metadata?.thinkingContent || '') +
                    (chunk.content || ''),
                },
              })
              break
            case 'done':
              updateMessage(assistantMessageId, {
                status: 'complete',
                updatedAt: Date.now(),
                metadata: {
                  model,
                  tokenUsage: chunk.tokenUsage,
                },
              })
              break
            case 'error':
              throw new Error(chunk.error)
          }
        }
      } catch (err) {
        const error = err instanceof Error ? err : new Error('Unknown error')
        setError(error.message)
        updateMessage(assistantMessageId, {
          status: 'error',
          content: `Error: ${error.message}`,
        })
        onError?.(error)
      } finally {
        setStreaming(false)
        abortControllerRef.current = null
      }
    },
    [
      conversationId,
      model,
      isStreaming,
      addMessage,
      updateMessage,
      appendToMessage,
      setStreaming,
      setError,
      setActiveConversation,
      createConversation,
      onError,
    ]
  )

  const stopStreaming = useCallback(() => {
    abortControllerRef.current?.abort()
    setStreaming(false)
  }, [setStreaming])

  const regenerateLastMessage = useCallback(async () => {
    const lastUserMessage = [...messages]
      .reverse()
      .find((m) => m.role === 'user')

    if (lastUserMessage) {
      // Find and remove the last assistant message
      const lastAssistantMessage = [...messages]
        .reverse()
        .find((m) => m.role === 'assistant' && m.createdAt > lastUserMessage.createdAt)

      if (lastAssistantMessage) {
        deleteMessage(lastAssistantMessage.id)
      }

      // Also remove the user message to resend it
      deleteMessage(lastUserMessage.id)

      // Resend the message
      await sendMessage(lastUserMessage.content)
    }
  }, [messages, deleteMessage, sendMessage])

  // Use historical messages if available, otherwise use local messages
  const displayMessages = conversationId && historicalMessages ? historicalMessages : messages

  return {
    messages: displayMessages,
    isStreaming,
    error,
    activeConversationId,
    sendMessage,
    stopStreaming,
    regenerateLastMessage,
  }
}
