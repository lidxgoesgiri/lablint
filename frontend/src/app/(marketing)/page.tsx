import { Bento } from "@/features/landing/bento";
import { FooterCta } from "@/features/landing/footer-cta";
import { Hero } from "@/features/landing/hero";
import { HowItWorks } from "@/features/landing/how-it-works";
import { Navbar } from "@/features/landing/navbar";
import { Personas } from "@/features/landing/personas";
import { SmoothScroll } from "@/features/landing/smooth-scroll";
import { Workflow } from "@/features/landing/workflow";
import { ApiWarmup } from "@/features/upload/api-warmup";

export default function Home() {
  return (
    <>
      <SmoothScroll />
      <ApiWarmup />
      <Navbar />
      <main id="main" className="flex-1">
        <Hero />
        <Workflow />
        <Bento />
        <HowItWorks />
        <Personas />
      </main>
      <FooterCta />
    </>
  );
}
