"use client";

import { Menu } from "@base-ui/react/menu";
import { Check, Monitor, Moon, Sun } from "lucide-react";
import { useState } from "react";
import { buttonVariants } from "@/components/ui/button";
import { useTheme, type ThemePreference } from "@/lib/theme";
import { cn } from "@/lib/utils";

const OPTIONS = [
  { value: "system", label: "System", Icon: Monitor },
  { value: "light", label: "Light", Icon: Sun },
  { value: "dark", label: "Dark", Icon: Moon },
] satisfies { value: ThemePreference; label: string; Icon: typeof Sun }[];

/**
 * The theme menu: System (follows the OS), Light or Dark. The button holds all three icons and
 * CSS shows the one of the stored choice (globals.css), so it is right from the first paint and
 * the server and the client render the same markup.
 */
export function ThemeToggle({ className }: { className?: string }) {
  const { preference, resolved, setPreference } = useTheme();
  const [announced, setAnnounced] = useState("");

  return (
    <>
      <Menu.Root>
        <Menu.Trigger aria-label="Color theme" className={cn(buttonVariants({ variant: "ghost", size: "icon-sm" }), className)}>
          {OPTIONS.map(({ value, Icon }) => (
            <Icon key={value} aria-hidden data-theme-icon={value} />
          ))}
        </Menu.Trigger>
        <Menu.Portal>
          {/* Above the landing page's fixed navbar (z-50). */}
          <Menu.Positioner align="end" sideOffset={8} className="z-[60]">
            <Menu.Popup
              data-lenis-prevent
              className="surface-raised min-w-44 origin-(--transform-origin) rounded-2xl p-1.5 text-sm outline-none transition-[opacity,scale] duration-(--dur-instant) data-ending-style:opacity-0 data-starting-style:scale-95 data-starting-style:opacity-0"
            >
              <Menu.RadioGroup
                value={preference}
                onValueChange={(value: ThemePreference) => {
                  setPreference(value);
                  setAnnounced(`${OPTIONS.find((option) => option.value === value)?.label} theme`);
                }}
              >
                {OPTIONS.map(({ value, label, Icon }) => (
                  <Menu.RadioItem
                    key={value}
                    value={value}
                    closeOnClick
                    className="flex h-9 cursor-default items-center gap-2.5 rounded-xl px-2.5 outline-none select-none data-highlighted:bg-muted"
                  >
                    <Icon aria-hidden className="size-4 text-muted-foreground" />
                    <span className="flex-1">
                      {label}
                      {value === "system" && preference === "system" && <span className="text-faint"> ({resolved})</span>}
                    </span>
                    <Menu.RadioItemIndicator>
                      <Check aria-hidden className="size-4" />
                    </Menu.RadioItemIndicator>
                  </Menu.RadioItem>
                ))}
              </Menu.RadioGroup>
            </Menu.Popup>
          </Menu.Positioner>
        </Menu.Portal>
      </Menu.Root>
      <span aria-live="polite" className="sr-only">
        {announced}
      </span>
    </>
  );
}
