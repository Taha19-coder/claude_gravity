"use client"

import Link from "next/link"
import { cn } from "@/lib/utils"
import { PropsWithChildren } from "react"

export function LinkComponent({
  className,
  children,
  ...props
}: PropsWithChildren<{
  className?: string
} & React.ComponentPropsWithoutRef<typeof Link>>) {
  return (
    <Link
      {...props}
      className={cn(
        "text-primary underline-offset-4 hover:underline cursor-pointer",
        className
      )}
    >
      {children}
    </Link>
  )
}
