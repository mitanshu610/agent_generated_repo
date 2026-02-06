import { memo } from 'react'
import { cn } from '@/lib/utils'
import type { TokenUsage as TokenUsageType } from '../types/chat.types'

interface TokenUsageProps {
  usage: TokenUsageType
  className?: string
}

export const TokenUsage = memo(function TokenUsage({
  usage,
  className,
}: TokenUsageProps) {
  return (
    <div
      className={cn(
        'flex items-center gap-3 text-xs text-muted-foreground',
        className
      )}
    >
      <span>
        Tokens: {usage.totalTokens.toLocaleString()}
      </span>
      <span className="text-muted-foreground/50">|</span>
      <span>
        Prompt: {usage.promptTokens.toLocaleString()}
      </span>
      <span className="text-muted-foreground/50">|</span>
      <span>
        Completion: {usage.completionTokens.toLocaleString()}
      </span>
    </div>
  )
})
