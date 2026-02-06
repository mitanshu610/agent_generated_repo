import { memo } from 'react'
import { ChatMessage } from './chat-message'
import type { ChatMessage as ChatMessageType } from '../types/chat.types'

interface ChatMessageListProps {
  messages: ChatMessageType[]
  isStreaming: boolean
  onCopy: (content: string) => void
  onRegenerate?: () => void
}

export const ChatMessageList = memo(function ChatMessageList({
  messages,
  isStreaming,
  onCopy,
  onRegenerate,
}: ChatMessageListProps) {
  return (
    <div className="flex flex-col">
      {messages.map((message, index) => (
        <ChatMessage
          key={message.id}
          message={message}
          isStreaming={isStreaming && index === messages.length - 1}
          onRegenerate={
            index === messages.length - 1 && message.role === 'assistant'
              ? onRegenerate
              : undefined
          }
          onCopy={onCopy}
        />
      ))}
    </div>
  )
})
