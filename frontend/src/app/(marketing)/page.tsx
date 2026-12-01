import { Bento } from "@/features/landing/bento";
import { FooterCta } from "@/features/landing/footer-cta";
import { Hero } from "@/features/landing/hero";
import { Navbar } from "@/features/landing/navbar";
import { SmoothScroll } from "@/features/landing/smooth-scroll";
import { Workflow } from "@/features/landing/workflow";

export default function Home() {
  return (
    <>
      <SmoothScroll />
      <Navbar />
      <main id="main" className="flex-1">
        <Hero />
        <Workflow />
        <Bento />
      </main>
      <FooterCta />
    </>
  );
}
