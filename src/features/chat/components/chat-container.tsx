import { useCallback } from 'react'
import { ChatMessage } from './chat-message'
import { ChatInput } from './chat-input'
import { ChatHeader } from './chat-header'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Button } from '@/components/ui/button'
import { ArrowDown, MessageSquare } from 'lucide-react'
import { useChat } from '../hooks/use-chat'
import { useScrollToBottom } from '../hooks/use-scroll-to-bottom'
import { useToast } from '@/hooks/use-toast'
import { cn } from '@/lib/utils'

interface ChatContainerProps {
  conversationId?: string
  model?: string
  onToggleSidebar?: () => void
  className?: string
}

export function ChatContainer({
  conversationId,
  model,
  onToggleSidebar,
  className,
}: ChatContainerProps) {
  const { toast } = useToast()

  const {
    messages,
    isStreaming,
    error,
    sendMessage,
    stopStreaming,
    regenerateLastMessage,
  } = useChat({
    conversationId,
    model,
    onError: (error) => {
      toast({
        variant: 'destructive',
        title: 'Error',
        description: error.message,
      })
    },
  })

  const {
    containerRef,
    scrollToBottom,
    showScrollButton,
  } = useScrollToBottom<HTMLDivElement>([messages])

  const handleCopy = useCallback(
    (content: string) => {
      navigator.clipboard.writeText(content)
      toast({
        title: 'Copied',
        description: 'Message copied to clipboard',
      })
    },
    [toast]
  )

  return (
    <div className={cn('flex h-full flex-col', className)}>
      {/* Header */}
      <ChatHeader
        conversationId={conversationId}
        model={model}
        messageCount={messages.length}
        onToggleSidebar={onToggleSidebar}
      />

      {/* Messages */}
      <div className="relative flex-1 overflow-hidden">
        <ScrollArea
          ref={containerRef}
          className="h-full"
        >
          <div className="flex flex-col">
            {messages.length === 0 ? (
              // Empty state
              <div className="flex h-full min-h-[400px] items-center justify-center p-8">
                <div className="text-center">
                  <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-primary/10">
                    <MessageSquare className="h-8 w-8 text-primary" />
                  </div>
                  <h2 className="text-2xl font-semibold">
                    How can I help you today?
                  </h2>
                  <p className="mt-2 text-muted-foreground">
                    Start a conversation by typing a message below.
                  </p>
                </div>
              </div>
            ) : (
              messages.map((message, index) => (
                <ChatMessage
                  key={message.id}
                  message={message}
                  isStreaming={isStreaming && index === messages.length - 1}
                  onRegenerate={
                    index === messages.length - 1 && message.role === 'assistant'
                      ? regenerateLastMessage
                      : undefined
                  }
                  onCopy={handleCopy}
                />
              ))
            )}
          </div>
        </ScrollArea>

        {/* Scroll to bottom button */}
        {showScrollButton && (
          <Button
            variant="secondary"
            size="icon"
            className="absolute bottom-4 right-4 rounded-full shadow-lg"
            onClick={scrollToBottom}
            aria-label="Scroll to bottom"
          >
            <ArrowDown className="h-4 w-4" />
          </Button>
        )}
      </div>

      {/* Input */}
      <ChatInput
        onSend={sendMessage}
        onStop={stopStreaming}
        isStreaming={isStreaming}
        disabled={!!error}
      />
    </div>
  )
}
