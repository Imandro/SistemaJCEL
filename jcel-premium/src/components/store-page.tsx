"use client";

import { accessories, products, services, testimonials } from "@/data/catalog";
import { ContactForm } from "@/components/store/contact-form";
import { MagneticLink } from "@/components/store/magnetic-link";
import { MouseGlow } from "@/components/store/mouse-glow";
import { useCart } from "@/context/cart-context";
import { CartItem } from "@/types/store";
import { whatsappMessages } from "@/utils/whatsapp";
import { AnimatePresence, MotionValue, motion, useScroll, useTransform } from "framer-motion";
import gsap from "gsap";
import {
  BatteryCharging,
  Camera,
  Globe,
  MapPin,
  Menu,
  MessageCircle,
  Minus,
  Plus,
  Search,
  ShieldCheck,
  ShoppingCart,
  Smartphone,
  Wrench,
  X,
} from "lucide-react";
import Image from "next/image";
import { useEffect, useMemo, useState } from "react";
import { Swiper, SwiperSlide } from "swiper/react";
import "swiper/css";

const navItems = ["Inicio", "Catálogo", "Accesorios", "Servicios", "Nosotros", "Contacto"];
const categories = ["Todos", "iPhone", "Samsung", "Xiaomi", "Motorola", "Tecno", "Infinix", "Google Pixel"];
const socialLinks = {
  facebook: process.env.NEXT_PUBLIC_FACEBOOK_URL || "https://www.facebook.com",
  instagram: process.env.NEXT_PUBLIC_INSTAGRAM_URL || "https://www.instagram.com",
  maps: process.env.NEXT_PUBLIC_MAPS_URL || "https://maps.google.com",
};

export function StorePage() {
  const { items, addItem, isOpen, toggleCart, removeItem, updateQuantity } = useCart();
  const [menuOpen, setMenuOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [activeCategory, setActiveCategory] = useState("Todos");
  const [quickView, setQuickView] = useState<(typeof products)[number] | null>(null);
  const [loading, setLoading] = useState(true);
  const [mouse, setMouse] = useState({ x: 0, y: 0 });
  const { scrollYProgress } = useScroll();
  const glow = useTransform(scrollYProgress, [0, 1], [0.2, 1]);

  useEffect(() => {
    const ctx = gsap.context(() => {
      gsap.fromTo(".hero-float", { y: 0 }, { y: -20, repeat: -1, yoyo: true, duration: 2.4, ease: "power1.inOut" });
    });
    return () => ctx.revert();
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => setLoading(false), 1400);
    return () => clearTimeout(timer);
  }, []);

  const filteredProducts = useMemo(
    () =>
      products.filter((product) => {
        const byCategory = activeCategory === "Todos" || product.category === activeCategory;
        const byQuery = product.name.toLowerCase().includes(query.toLowerCase());
        return byCategory && byQuery;
      }),
    [activeCategory, query]
  );

  const glowOrb = useTransform(scrollYProgress, [0, 1], [0, 180]);

  return (
    <div
      className="bg-[#030712] text-white"
      onMouseMove={(event) => setMouse({ x: event.clientX, y: event.clientY })}
    >
      <MouseGlow x={mouse.x} y={mouse.y} />
      <AnimatePresence>
        {loading && (
          <motion.div
            initial={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-[60] grid place-items-center bg-[#020617]"
          >
            <motion.div
              initial={{ scale: 0.8, opacity: 0.4 }}
              animate={{ scale: 1, opacity: 1 }}
              className="text-center"
            >
              <Image src="/logo-jcel.png" alt="Logo JCEL" width={96} height={96} className="mx-auto mix-blend-screen" priority />
              <p className="mt-3 text-sm uppercase tracking-[0.3em] text-cyan-300">Cargando experiencia premium</p>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      <motion.div className="fixed left-0 top-0 z-50 h-1 bg-cyan-400" style={{ width: useTransform(scrollYProgress, [0, 1], ["0%", "100%"]) }} />
      <motion.div
        className="pointer-events-none fixed -left-24 top-1/3 z-0 h-72 w-72 rounded-full bg-cyan-400/10 blur-[90px]"
        style={{ y: glowOrb }}
      />
      <Navbar menuOpen={menuOpen} setMenuOpen={setMenuOpen} onCart={toggleCart} />
      <Hero glow={glow} />

      <main className="mx-auto max-w-7xl space-y-20 px-4 pb-24 md:px-8">
        <section id="catalogo" className="space-y-8">
          <SectionTitle title="Catálogo Premium" subtitle="Explora tecnología de alto nivel, sin distracciones y con asesoría instantánea." />
          <div className="flex flex-wrap gap-3">
            <div className="flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-4 py-2">
              <Search className="h-4 w-4 text-cyan-300" />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Buscar modelo..." className="bg-transparent text-sm outline-none placeholder:text-white/50" />
            </div>
            {categories.map((cat) => (
              <button key={cat} onClick={() => setActiveCategory(cat)} className={`rounded-full px-4 py-2 text-sm transition ${activeCategory === cat ? "bg-cyan-400 text-black" : "bg-white/10 hover:bg-white/20"}`}>
                {cat}
              </button>
            ))}
          </div>
          <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
            {filteredProducts.map((product) => (
              <motion.article key={product.id} whileHover={{ y: -8 }} className="rounded-3xl border border-white/10 bg-white/5 p-4 backdrop-blur-xl">
                <div className="relative h-56 overflow-hidden rounded-2xl bg-black/50 p-3">
                  <Image src={product.image} alt={product.name} fill sizes="(max-width: 768px) 100vw, 33vw" loading="lazy" className="object-contain transition duration-500 hover:scale-105" />
                </div>
                <h3 className="mt-4 text-xl font-semibold">{product.name}</h3>
                <ul className="mt-2 space-y-1 text-sm text-white/70">{product.specs.map((spec) => <li key={spec}>• {spec}</li>)}</ul>
                <div className="mt-4 flex gap-2">
                  <a href={whatsappMessages.producto(product.name)} target="_blank" rel="noreferrer" className="flex-1 rounded-full bg-cyan-400 px-4 py-2 text-center text-sm font-semibold text-black">Consultar</a>
                  <button onClick={() => addItem({ id: product.id, name: product.name, type: "producto" })} className="rounded-full border border-white/30 px-4 py-2 text-sm hover:bg-white/10">Agregar al carrito</button>
                  <button onClick={() => setQuickView(product)} className="rounded-full border border-cyan-300/40 px-4 py-2 text-sm text-cyan-200">Vista rápida</button>
                </div>
              </motion.article>
            ))}
          </div>
        </section>

        <section id="accesorios" className="space-y-6">
          <SectionTitle title="Accesorios Premium" subtitle="Complementa tu equipo con accesorios elegantes y funcionales." />
          <Swiper spaceBetween={20} slidesPerView={1.1} breakpoints={{ 768: { slidesPerView: 2.2 }, 1200: { slidesPerView: 3.2 } }}>
            {accessories.map((item) => (
              <SwiperSlide key={item.id}>
                <div className="rounded-3xl border border-white/10 bg-white/5 p-4 backdrop-blur-xl">
                  <div className="relative h-44 overflow-hidden rounded-2xl bg-black/50 p-3">
                    <Image src={item.image} alt={item.name} fill sizes="(max-width: 768px) 100vw, 30vw" loading="lazy" className="object-contain transition duration-500 hover:scale-110" />
                  </div>
                  <h3 className="mt-3 text-lg font-semibold">{item.name}</h3>
                  <p className="text-sm text-white/70">{item.description}</p>
                  <div className="mt-3 flex gap-2">
                    <MagneticLink href={whatsappMessages.producto(item.name)} className="rounded-full bg-cyan-400 px-4 py-2 text-sm font-semibold text-black">Consultar</MagneticLink>
                    <button onClick={() => addItem({ id: item.id, name: item.name, type: "accesorio" })} className="rounded-full border border-white/30 px-4 py-2 text-sm">Agregar</button>
                  </div>
                </div>
              </SwiperSlide>
            ))}
          </Swiper>
        </section>

        <section id="servicios" className="space-y-6">
          <SectionTitle title="Servicios Técnicos" subtitle="Reparación y soporte especializado con atención inmediata por WhatsApp." />
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {services.map((service, index) => (
              <motion.div key={service.id} initial={{ opacity: 0, y: 18 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: index * 0.05 }} className="rounded-2xl border border-cyan-200/10 bg-white/5 p-4 hover:shadow-[0_0_35px_rgba(34,211,238,.25)]">
                <div className="mb-3 inline-flex rounded-full bg-cyan-400/15 p-2 text-cyan-200">{index % 3 === 0 ? <Wrench /> : index % 3 === 1 ? <BatteryCharging /> : <ShieldCheck />}</div>
                <h3 className="font-semibold">{service.title}</h3>
                <p className="mt-1 text-sm text-white/70">{service.description}</p>
                <a href={service.whatsappType === "reparacion" ? whatsappMessages.reparacion() : whatsappMessages.disponibilidad()} target="_blank" rel="noreferrer" className="mt-3 inline-flex rounded-full border border-cyan-300/40 px-4 py-2 text-sm text-cyan-200">WhatsApp</a>
              </motion.div>
            ))}
          </div>
        </section>

        <section className="grid gap-4 md:grid-cols-5">
          {[
            "+500 Clientes satisfechos",
            "+1000 Reparaciones realizadas",
            "Atención rápida",
            "Garantía de servicio",
            "Técnicos especializados",
          ].map((item) => (
            <motion.div key={item} whileInView={{ opacity: [0, 1], y: [15, 0] }} viewport={{ once: true }} className="rounded-2xl border border-white/10 bg-white/5 p-4 text-center text-sm">
              {item}
            </motion.div>
          ))}
        </section>

        <section className="space-y-4">
          <SectionTitle title="Testimonios" subtitle="Historias reales de clientes satisfechos con JCEL." />
          <Swiper spaceBetween={16} slidesPerView={1.1} breakpoints={{ 768: { slidesPerView: 2.1 }, 1200: { slidesPerView: 3 } }}>
            {testimonials.map((t) => (
              <SwiperSlide key={t.name}>
                <div className="rounded-2xl border border-white/15 bg-white/10 p-6 backdrop-blur-xl">
                  <div className="mb-3 inline-flex h-10 w-10 items-center justify-center rounded-full bg-cyan-400/20">
                    <Smartphone className="h-4 w-4 text-cyan-200" />
                  </div>
                  <p className="text-white/80">{t.text}</p>
                  <p className="mt-4 text-sm font-semibold">{t.name}</p>
                  <p className="text-xs text-white/60">{t.role}</p>
                </div>
              </SwiperSlide>
            ))}
          </Swiper>
        </section>

        <section id="nosotros" className="space-y-4">
          <SectionTitle title="Galería JCEL" subtitle="Espacios, reparaciones y momentos reales con nuestros clientes." />
          <div className="columns-1 gap-4 space-y-4 md:columns-2 xl:columns-3">
            {[...products, ...products.slice(0, 2)].map((item, index) => (
              <motion.div key={`${item.id}-${index}`} whileInView={{ opacity: [0, 1], y: [20, 0] }} viewport={{ once: true }}>
                <div className="relative mb-4 overflow-hidden rounded-2xl border border-white/10">
                  <Image
                    src={item.image}
                    alt={`Galería ${item.name}`}
                    width={800}
                    height={1000}
                    loading="lazy"
                    className="h-auto w-full object-cover transition duration-500 hover:scale-105"
                  />
                </div>
              </motion.div>
            ))}
          </div>
        </section>

        <section id="contacto" className="grid gap-6 md:grid-cols-2">
          <div className="rounded-3xl border border-white/10 bg-white/5 p-6 backdrop-blur-xl">
            <h3 className="text-2xl font-semibold">Conecta con JCEL</h3>
            <p className="mt-2 text-white/70">Atención personalizada en WhatsApp, redes sociales y tienda física.</p>
            <div className="mt-4 space-y-2 text-sm text-white/80">
              <p>WhatsApp: Atención inmediata</p>
              <p>Facebook / Instagram / TikTok: JCEL Oficial</p>
              <p>Google Maps: JCEL Technology Store</p>
              <p>Horario: Lunes a Sábado, 9:00 AM - 7:00 PM</p>
            </div>
          </div>
          <ContactForm />
        </section>

        <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <a href={whatsappMessages.disponibilidad()} target="_blank" rel="noreferrer" className="rounded-2xl border border-white/10 bg-white/5 p-4 hover:bg-white/10">
            <MessageCircle className="mb-2 h-5 w-5 text-cyan-300" />
            <p className="font-semibold">WhatsApp</p>
            <p className="text-sm text-white/70">Atención inmediata y asesoría personalizada.</p>
          </a>
          <a href={socialLinks.facebook} target="_blank" rel="noreferrer" className="rounded-2xl border border-white/10 bg-white/5 p-4 hover:bg-white/10">
            <Globe className="mb-2 h-5 w-5 text-cyan-300" />
            <p className="font-semibold">Facebook</p>
            <p className="text-sm text-white/70">Promociones, novedades y soporte.</p>
          </a>
          <a href={socialLinks.instagram} target="_blank" rel="noreferrer" className="rounded-2xl border border-white/10 bg-white/5 p-4 hover:bg-white/10">
            <Camera className="mb-2 h-5 w-5 text-cyan-300" />
            <p className="font-semibold">Instagram / TikTok</p>
            <p className="text-sm text-white/70">Contenido visual y testimonios.</p>
          </a>
          <a href={socialLinks.maps} target="_blank" rel="noreferrer" className="rounded-2xl border border-white/10 bg-white/5 p-4 hover:bg-white/10">
            <MapPin className="mb-2 h-5 w-5 text-cyan-300" />
            <p className="font-semibold">Google Maps</p>
            <p className="text-sm text-white/70">Encuéntranos fácilmente en tienda.</p>
          </a>
        </section>
      </main>

      <Footer />
      <CartDrawer open={isOpen} onClose={toggleCart} items={items} removeItem={removeItem} updateQuantity={updateQuantity} />
      <a href={whatsappMessages.disponibilidad()} target="_blank" rel="noreferrer" className="fixed bottom-6 right-6 z-40 inline-flex h-14 w-14 items-center justify-center rounded-full bg-green-500 shadow-[0_0_24px_rgba(34,197,94,.65)]"><MessageCircle /></a>

      <AnimatePresence>
        {quickView && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-4">
            <motion.div initial={{ y: 30 }} animate={{ y: 0 }} exit={{ y: 30 }} className="w-full max-w-2xl rounded-3xl border border-white/20 bg-[#0b1220] p-6">
              <button onClick={() => setQuickView(null)} className="ml-auto block"><X /></button>
              <h3 className="text-2xl font-semibold">{quickView.name}</h3>
              <p className="mt-2 text-white/70">{quickView.description}</p>
              <div className="mt-5 grid gap-5 md:grid-cols-2">
                <div>
                  <p className="mb-2 text-sm font-semibold uppercase tracking-[0.12em] text-cyan-300">
                    Especificaciones
                  </p>
                  <ul className="space-y-2 text-sm text-white/80">
                    {quickView.specs.map((spec) => (
                      <li key={spec}>• {spec}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="mb-2 text-sm font-semibold uppercase tracking-[0.12em] text-cyan-300">
                    Opciones disponibles
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {quickView.options.map((option) => (
                      <span
                        key={option}
                        className="rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs text-white/90"
                      >
                        {option}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
              <div className="mt-6 flex flex-wrap gap-3">
                <button
                  onClick={() =>
                    addItem({ id: quickView.id, name: quickView.name, type: "producto" })
                  }
                  className="rounded-full border border-white/30 px-4 py-2 text-sm font-medium text-white hover:bg-white/10"
                >
                  Agregar al carrito
                </button>
                <a href={whatsappMessages.producto(quickView.name)} target="_blank" rel="noreferrer" className="inline-flex rounded-full bg-cyan-400 px-4 py-2 font-semibold text-black">Consultar por WhatsApp</a>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function Navbar({ menuOpen, setMenuOpen, onCart }: { menuOpen: boolean; setMenuOpen: (value: boolean) => void; onCart: () => void }) {
  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-black/40 backdrop-blur-xl">
      <nav className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 md:px-8">
        <a href="#inicio" className="flex items-center gap-2 text-xl font-semibold"><Image src="/logo-jcel.png" alt="Logo JCEL" width={34} height={34} className="mix-blend-screen" /><span>JCEL</span></a>
        <div className="hidden items-center gap-6 md:flex">{navItems.map((item) => <a key={item} href={`#${item.toLowerCase()}`} className="text-sm text-white/80 hover:text-cyan-300">{item}</a>)}</div>
        <div className="flex items-center gap-3">
          <button className="rounded-full bg-white/10 p-2"><Search className="h-4 w-4" /></button>
          <button onClick={onCart} className="rounded-full bg-cyan-400 p-2 text-black"><ShoppingCart className="h-4 w-4" /></button>
          <button onClick={() => setMenuOpen(!menuOpen)} className="rounded-full bg-white/10 p-2 md:hidden"><Menu className="h-4 w-4" /></button>
        </div>
      </nav>
      <AnimatePresence>{menuOpen && <motion.div initial={{ height: 0 }} animate={{ height: "auto" }} exit={{ height: 0 }} className="overflow-hidden border-t border-white/10 bg-black/80 px-4 py-2 md:hidden">{navItems.map((item) => <a key={item} href={`#${item.toLowerCase()}`} className="block py-2 text-sm text-white/80">{item}</a>)}</motion.div>}</AnimatePresence>
    </header>
  );
}

function Hero({ glow }: { glow: MotionValue<number> }) {
  return (
    <section id="inicio" className="relative grid min-h-[88vh] place-items-center overflow-hidden px-4 text-center md:px-8">
      <motion.div style={{ opacity: glow }} className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_30%_20%,rgba(6,182,212,.22),transparent_40%),radial-gradient(circle_at_70%_80%,rgba(59,130,246,.18),transparent_40%)]" />
      <div className="hero-float relative z-10 mx-auto max-w-4xl">
        <Image src="/logo-jcel.png" alt="Logo JCEL" width={90} height={90} className="mx-auto mb-6 mix-blend-screen" priority />
        <motion.h1 initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="text-4xl font-semibold md:text-6xl">Tecnología Premium en Tus Manos</motion.h1>
        <p className="mx-auto mt-5 max-w-2xl text-white/75 md:text-lg">Teléfonos, accesorios y reparaciones profesionales con atención rápida y personalizada.</p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <a href="#catalogo" className="rounded-full bg-cyan-400 px-6 py-3 font-semibold text-black">Ver Catálogo</a>
          <MagneticLink href={whatsappMessages.disponibilidad()} className="rounded-full border border-white/30 px-6 py-3">Contactar por WhatsApp</MagneticLink>
        </div>
      </div>
    </section>
  );
}

function SectionTitle({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div>
      <h2 className="text-3xl font-semibold md:text-4xl">{title}</h2>
      <p className="mt-2 text-white/70">{subtitle}</p>
    </div>
  );
}

interface CartDrawerProps {
  open: boolean;
  onClose: () => void;
  items: CartItem[];
  removeItem: (id: string) => void;
  updateQuantity: (id: string, quantity: number) => void;
}

function CartDrawer({ open, onClose, items, removeItem, updateQuantity }: CartDrawerProps) {
  return (
    <AnimatePresence>
      {open && (
        <motion.aside initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }} className="fixed right-0 top-0 z-50 h-full w-full max-w-sm border-l border-white/10 bg-[#020617] p-5">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-xl font-semibold">Carrito inteligente</h3>
            <button onClick={onClose}><X /></button>
          </div>
          <div className="space-y-3">
            {items.length === 0 && <p className="text-sm text-white/60">Tu carrito está vacío.</p>}
            {items.map((item) => (
              <div key={item.id} className="rounded-xl border border-white/10 p-3">
                <p className="font-medium">{item.name}</p>
                <div className="mt-2 flex items-center gap-2">
                  <button onClick={() => updateQuantity(item.id, item.quantity - 1)}><Minus className="h-4 w-4" /></button>
                  <span>{item.quantity}</span>
                  <button onClick={() => updateQuantity(item.id, item.quantity + 1)}><Plus className="h-4 w-4" /></button>
                  <button onClick={() => removeItem(item.id)} className="ml-auto text-sm text-red-300">Eliminar</button>
                </div>
              </div>
            ))}
          </div>
          <a href={whatsappMessages.pedido(items)} target="_blank" rel="noreferrer" className="mt-6 block rounded-full bg-green-500 px-4 py-3 text-center font-semibold text-black">Enviar pedido por WhatsApp</a>
        </motion.aside>
      )}
    </AnimatePresence>
  );
}

function Footer() {
  return (
    <footer className="border-t border-white/10 bg-black/40 px-4 py-10 md:px-8">
      <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 md:flex-row">
        <div className="flex items-center gap-2">
          <Image src="/logo-jcel.png" alt="Logo JCEL" width={30} height={30} className="mix-blend-screen" />
          <span className="font-semibold">JCEL</span>
        </div>
        <p className="text-sm text-white/60">Tecnología premium, servicio profesional y atención inmediata por WhatsApp.</p>
        <div className="text-sm text-white/60">© {new Date().getFullYear()} JCEL</div>
      </div>
    </footer>
  );
}

