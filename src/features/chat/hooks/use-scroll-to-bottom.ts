import { useRef, useEffect, useCallback, useState } from 'react'

interface UseScrollToBottomOptions {
  threshold?: number
  behavior?: ScrollBehavior
}

export function useScrollToBottom<T extends HTMLElement>(
  dependencies: unknown[],
  options: UseScrollToBottomOptions = {}
) {
  const { threshold = 100, behavior = 'smooth' } = options
  const containerRef = useRef<T>(null)
  const [isAtBottom, setIsAtBottom] = useState(true)
  const [showScrollButton, setShowScrollButton] = useState(false)

  const scrollToBottom = useCallback(() => {
    if (containerRef.current) {
      containerRef.current.scrollTo({
        top: containerRef.current.scrollHeight,
        behavior,
      })
    }
  }, [behavior])

  const handleScroll = useCallback(() => {
    if (containerRef.current) {
      const { scrollTop, scrollHeight, clientHeight } = containerRef.current
      const distanceFromBottom = scrollHeight - scrollTop - clientHeight
      const atBottom = distanceFromBottom <= threshold

      setIsAtBottom(atBottom)
      setShowScrollButton(!atBottom)
    }
  }, [threshold])

  // Auto-scroll when dependencies change and user is at bottom
  useEffect(() => {
    if (isAtBottom) {
      scrollToBottom()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, dependencies)

  // Add scroll listener
  useEffect(() => {
    const container = containerRef.current
    if (container) {
      container.addEventListener('scroll', handleScroll)
      return () => container.removeEventListener('scroll', handleScroll)
    }
  }, [handleScroll])

  return {
    containerRef,
    scrollToBottom,
    isAtBottom,
    showScrollButton,
  }
}
