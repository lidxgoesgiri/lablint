import { Bento } from "@/features/landing/bento";
import { FooterCta } from "@/features/landing/footer-cta";
import { Hero } from "@/features/landing/hero";
import { HowItWorks } from "@/features/landing/how-it-works";
import { Navbar } from "@/features/landing/navbar";
import { ParticleBackdrop } from "@/features/landing/particle-backdrop";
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
      <ParticleBackdrop />
      <main id="main" className="flex-1 overflow-x-clip">
        <Hero />
        {/* Every section here covers the particle field where it has text; the hero and the
            footer do so themselves. */}
        <div className="*:field-cover">
          <Workflow />
          <Bento />
          <HowItWorks />
          <Personas />
        </div>
      </main>
      <FooterCta />
    </>
  );
}
