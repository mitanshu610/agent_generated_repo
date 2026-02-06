import { memo, useMemo } from 'react'
import { cn } from '@/lib/utils'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { Copy, RotateCcw, ThumbsUp, ThumbsDown } from 'lucide-react'
import { MarkdownRenderer } from './markdown-renderer'
import { ThinkingIndicator } from './thinking-indicator'
import { TokenUsage } from './token-usage'
import type { ChatMessage as ChatMessageType } from '../types/chat.types'

interface ChatMessageProps {
  message: ChatMessageType
  isStreaming?: boolean
  onRegenerate?: () => void
  onCopy?: (content: string) => void
}

export const ChatMessage = memo(function ChatMessage({
  message,
  isStreaming = false,
  onRegenerate,
  onCopy,
}: ChatMessageProps) {
  const isUser = message.role === 'user'
  const isAssistant = message.role === 'assistant'

  const formattedTime = useMemo(() => {
    return new Date(message.createdAt).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    })
  }, [message.createdAt])

  return (
    <div
      className={cn(
        'group flex gap-4 px-4 py-6',
        isUser ? 'bg-transparent' : 'bg-muted/50'
      )}
      role="article"
      aria-label={`${message.role} message`}
    >
      {/* Avatar */}
      <Avatar className="h-8 w-8 shrink-0">
        {isUser ? (
          <>
            <AvatarImage src="/user-avatar.png" alt="User" />
            <AvatarFallback>U</AvatarFallback>
          </>
        ) : (
          <>
            <AvatarImage src="/ai-avatar.png" alt="AI" />
            <AvatarFallback className="bg-primary text-primary-foreground">
              AI
            </AvatarFallback>
          </>
        )}
      </Avatar>

      {/* Content */}
      <div className="flex-1 space-y-2 overflow-hidden">
        <div className="flex items-center gap-2">
          <span className="font-semibold">
            {isUser ? 'You' : 'Assistant'}
          </span>
          <span className="text-xs text-muted-foreground">{formattedTime}</span>
        </div>

        {/* Thinking indicator */}
        {isAssistant && message.metadata?.thinkingContent && (
          <ThinkingIndicator content={message.metadata.thinkingContent} />
        )}

        {/* Message content */}
        <div className="prose prose-neutral dark:prose-invert max-w-none">
          {isStreaming && message.status === 'streaming' ? (
            <div className="flex items-start gap-1">
              <MarkdownRenderer content={message.content} />
              <span className="inline-block h-5 w-1 animate-pulse bg-primary" />
            </div>
          ) : (
            <MarkdownRenderer content={message.content} />
          )}
        </div>

        {/* Token usage */}
        {isAssistant && message.metadata?.tokenUsage && (
          <TokenUsage usage={message.metadata.tokenUsage} />
        )}

        {/* Actions */}
        {isAssistant && message.status === 'complete' && (
          <div className="flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100">
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8"
              onClick={() => onCopy?.(message.content)}
              aria-label="Copy message"
            >
              <Copy className="h-4 w-4" />
            </Button>
            {onRegenerate && (
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8"
                onClick={onRegenerate}
                aria-label="Regenerate response"
              >
                <RotateCcw className="h-4 w-4" />
              </Button>
            )}
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8"
              aria-label="Good response"
            >
              <ThumbsUp className="h-4 w-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8"
              aria-label="Bad response"
            >
              <ThumbsDown className="h-4 w-4" />
            </Button>
          </div>
        )}
      </div>
    </div>
  )
})
