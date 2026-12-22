"use client";

import { type MutationCacheNotifyEvent, type QueryCacheNotifyEvent, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Moon, Sunrise } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { buttonVariants } from "@/components/ui/button";
import { runsApi } from "@/lib/api/runs";
import { HEALTH_URL, isAsleep } from "@/lib/api/runs-http";

const NOTICE = {
  waking: { title: "The server is waking up.", text: "This page is ready again in about a minute, without a reload." },
  asleep: {
    title: "The server is asleep.",
    text: "Wake it in a new tab. If that asks whether you are human, confirm it there. This page is ready about a minute later, without a reload.",
  },
  opened: {
    title: "The server is waking up.",
    text: "If the new tab asks whether you are human, confirm it there. This page is ready about a minute later, without a reload.",
  },
};

/**
 * The API's free host puts it to sleep when idle, and refuses most requests that would wake it. As
 * soon as one was refused, this wakes the API from the visitor's own browser. When the host refuses
 * that too, only opening the API's address does it, so it offers that. Once the API answers, it loads
 * what had failed.
 */
export function WakeServer() {
  const client = useQueryClient();
  const [server, setServer] = useState<"up" | keyof typeof NOTICE>("up");
  const tab = useRef<Window | null>(null);

  useEffect(() => {
    const listen = (event: QueryCacheNotifyEvent | MutationCacheNotifyEvent) => {
      if (event.type === "updated" && event.action.type === "error" && isAsleep(event.action.error)) {
        setServer((now) => (now === "up" ? "waking" : now));
      }
    };
    const stops = [client.getQueryCache().subscribe(listen), client.getMutationCache().subscribe(listen)];
    return () => stops.forEach((stop) => stop());
  }, [client]);

  useEffect(() => {
    if (server === "up") return;
    const since = Date.now();
    let left = false;
    let timer = 0;
    const wait = () => {
      timer = window.setTimeout(ask, server === "asleep" ? 20_000 : 3000);
    };
    const ask = async () => {
      const up = await runsApi.listLabs().then(
        () => true,
        () => false,
      );
      if (left) return;
      if (up) {
        tab.current?.close();
        setServer("up");
        void client.refetchQueries({ predicate: (q) => isAsleep(q.state.error) });
      } else if (server !== "asleep" && Date.now() - since > 120_000) setServer("asleep");
      else wait();
    };
    wait();
    if (server === "waking") void runsApi.wake().then((answered) => answered || left || setServer("asleep"));
    return () => {
      left = true;
      window.clearTimeout(timer);
    };
  }, [client, server]);

  const notice = server === "up" ? null : NOTICE[server];
  const Icon = server === "asleep" ? Moon : Sunrise;
  return (
    <div aria-live="polite" className="sticky top-16 z-30 mx-auto w-full max-w-7xl px-4 sm:px-6">
      {notice && (
        <div
          data-wake-server
          className="surface-raised mt-4 flex flex-wrap items-center gap-x-4 gap-y-3 rounded-2xl px-4 py-3 text-[0.8125rem] leading-relaxed text-muted-foreground transition-opacity duration-(--dur-fast) starting:opacity-0"
        >
          <p className="flex min-w-0 flex-1 basis-64 items-start gap-2.5">
            <Icon aria-hidden className="mt-0.5 size-4 shrink-0 text-sev-info" />
            <span>
              <strong className="font-medium text-foreground">{notice.title}</strong> {notice.text}
            </span>
          </p>
          {server !== "waking" && (
            <a
              href={HEALTH_URL}
              target="_blank"
              rel="noreferrer"
              className={buttonVariants({ variant: server === "asleep" ? "default" : "outline", size: "sm" })}
              onClick={(event) => {
                // A tab opened by script can be closed again. When the browser allows none, the link opens it.
                tab.current = window.open(HEALTH_URL, "lablint-server");
                if (tab.current) event.preventDefault();
                setServer("opened");
              }}
            >
              {server === "asleep" ? "Wake the server" : "Open it again"}
              <ExternalLink aria-hidden />
            </a>
          )}
        </div>
      )}
    </div>
  );
}
