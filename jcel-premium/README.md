# JCEL Premium

Tienda web futurista y premium para JCEL, enfocada en conversiones por WhatsApp.

## Stack

- Next.js 14 (App Router)
- TypeScript
- Tailwind CSS
- Framer Motion
- GSAP
- Swiper.js
- Lucide React
- Context API (carrito inteligente)

## Funcionalidades principales

- Catálogo premium con búsqueda y filtros
- Accesorios con slider moderno
- Servicios técnicos con CTA directo a WhatsApp
- Carrito lateral con generación automática de pedido por WhatsApp
- Vista rápida de productos en modal
- Loader con logo JCEL
- Navbar sticky glassmorphism y menú móvil animado
- Testimonios, galería masonry y sección de contacto
- SEO base con Open Graph, Twitter Card, robots y sitemap

## Ejecutar en local

```bash
npm install
npm run dev
```

Abrir en: [http://localhost:3000](http://localhost:3000)

## Build de producción

```bash
npm run lint
npm run build
npm run start
```

## Despliegue en Netlify

Este proyecto ya incluye `netlify.toml` y `@netlify/plugin-nextjs`.

Pasos:

1. Subir el proyecto a un repositorio Git.
2. Conectar el repositorio en Netlify.
3. Verificar:
   - Build command: `npm run build`
   - Publish directory: `.next`
4. Desplegar.

## Configuración importante

- Crea un archivo `.env.local` tomando como base `.env.example`.
- Configura:
  - `NEXT_PUBLIC_WHATSAPP_NUMBER`
  - `NEXT_PUBLIC_SITE_URL`
  - `NEXT_PUBLIC_FACEBOOK_URL`
  - `NEXT_PUBLIC_INSTAGRAM_URL`
  - `NEXT_PUBLIC_MAPS_URL`
- Si tienes logo oficial final, reemplaza `public/logo-jcel.svg`.
