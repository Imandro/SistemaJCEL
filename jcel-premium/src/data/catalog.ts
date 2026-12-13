import { Accessory, Product, Service } from "@/types/store";

export const products: Product[] = [
  {
    id: "iphone-15-pro-max",
    name: "iPhone 15 Pro Max",
    category: "iPhone",
    image: "https://fdn2.gsmarena.com/vv/bigpic/apple-iphone-15-pro-max.jpg",
    specs: ["Chip A17 Pro", "Cámara Pro 48 MP", "Titanio aeroespacial"],
    options: ["256 GB", "512 GB", "1 TB", "Negro Titanio", "Azul Titanio"],
    description: "Rendimiento extremo, acabados premium y experiencia fluida.",
  },
  {
    id: "samsung-s24-ultra",
    name: "Samsung Galaxy S24 Ultra",
    category: "Samsung",
    image:
      "https://fdn2.gsmarena.com/vv/bigpic/samsung-galaxy-s24-ultra-5g-sm-s928.jpg",
    specs: ["Galaxy AI", "Zoom avanzado", "Pantalla Dynamic AMOLED"],
    options: ["256 GB", "512 GB", "1 TB", "Titanium Gray", "Titanium Violet"],
    description: "Potencia profesional para productividad y creatividad.",
  },
  {
    id: "redmi-note-14-pro",
    name: "Redmi Note 14 Pro",
    category: "Xiaomi",
    image: "https://fdn2.gsmarena.com/vv/bigpic/xiaomi-redmi-note-14-pro-5g.jpg",
    specs: ["Carga rápida", "Cámara de alta resolución", "Pantalla fluida"],
    options: ["256 GB", "512 GB", "Negro", "Azul", "Verde"],
    description: "Balance perfecto entre rendimiento y diseño moderno.",
  },
  {
    id: "motorola-edge-50",
    name: "Motorola Edge 50",
    category: "Motorola",
    image: "https://fdn2.gsmarena.com/vv/bigpic/motorola-edge-50-pro.jpg",
    specs: ["Pantalla pOLED", "Sonido Dolby", "Diseño premium"],
    options: ["256 GB", "512 GB", "Black Beauty", "Lavender"],
    description: "Elegancia y potencia para uso diario intensivo.",
  },
  {
    id: "google-pixel-9",
    name: "Google Pixel 9",
    category: "Google Pixel",
    image:
      "https://fdn.gsmarena.com/imgroot/news/24/08/google-pixel-9-pro-official/-728x314/gsmarena_001.jpg",
    specs: ["Cámara computacional", "Android puro", "IA integrada"],
    options: ["128 GB", "256 GB", "Obsidian", "Porcelain"],
    description: "Fotografía inteligente y software optimizado.",
  },
  {
    id: "tecno-spark-20",
    name: "Tecno Spark 20",
    category: "Tecno",
    image: "https://fdn2.gsmarena.com/vv/bigpic/tecno-spark-20.jpg",
    specs: ["Diseño juvenil", "Batería duradera", "Pantalla inmersiva"],
    options: ["128 GB", "256 GB", "Cyber White", "Gravity Black"],
    description: "Excelente opción para productividad y entretenimiento.",
  },
  {
    id: "infinix-zero-30",
    name: "Infinix Zero 30",
    category: "Infinix",
    image: "https://fdn2.gsmarena.com/vv/bigpic/infinix-zero-30-4g.jpg",
    specs: ["Cámara de alta nitidez", "Carga rápida", "Acabado premium"],
    options: ["256 GB", "Rome Green", "Golden Hour"],
    description: "Velocidad, diseño y versatilidad en una sola experiencia.",
  },
];

export const accessories: Accessory[] = [
  { id: "airpods", name: "AirPods", image: products[0].image, description: "Audio inmersivo y conexión instantánea." },
  { id: "smartwatch", name: "Smartwatch", image: products[1].image, description: "Monitorea tu día con estilo tecnológico." },
  { id: "audifonos-gamer", name: "Audífonos gamer", image: products[2].image, description: "Precisión sonora para gaming competitivo." },
  { id: "bocina-bluetooth", name: "Bocinas Bluetooth", image: products[3].image, description: "Potencia portátil con sonido envolvente." },
  { id: "cases", name: "Cases", image: products[4].image, description: "Protección premium con acabados elegantes." },
  { id: "cargadores", name: "Cargadores", image: products[5].image, description: "Carga confiable y eficiente en todo momento." },
  { id: "power-banks", name: "Power banks", image: products[6].image, description: "Energía extra para jornadas exigentes." },
  { id: "protectores", name: "Protectores de pantalla", image: products[0].image, description: "Defensa avanzada contra golpes y rayones." },
];

export const services: Service[] = [
  { id: "pantalla", title: "Reparación de pantalla", description: "Cambio profesional con componentes de alta calidad.", whatsappType: "reparacion" },
  { id: "bateria", title: "Cambio de batería", description: "Mayor autonomía y rendimiento estable.", whatsappType: "reparacion" },
  { id: "desbloqueo", title: "Desbloqueo de teléfonos", description: "Recupera acceso de forma segura.", whatsappType: "disponibilidad" },
  { id: "liberacion", title: "Liberación de operadora", description: "Usa tu equipo con la operadora que elijas.", whatsappType: "disponibilidad" },
  { id: "centro-carga", title: "Reparación de centro de carga", description: "Diagnóstico preciso y reparación rápida.", whatsappType: "reparacion" },
  { id: "diagnostico", title: "Diagnóstico técnico", description: "Evaluación completa para detectar fallas.", whatsappType: "reparacion" },
  { id: "software", title: "Actualización de software", description: "Mejora seguridad y rendimiento del sistema.", whatsappType: "disponibilidad" },
  { id: "recuperacion", title: "Recuperación de sistema", description: "Rescate profesional de sistema y datos.", whatsappType: "reparacion" },
];

export const testimonials = [
  { name: "María G.", role: "Cliente frecuente", text: "Atención impecable, rápida y muy profesional. Mi equipo quedó como nuevo." },
  { name: "Luis R.", role: "Emprendedor", text: "Compré mi smartphone y accesorios con asesoría personalizada por WhatsApp." },
  { name: "Karla P.", role: "Creadora de contenido", text: "Servicio premium real. Excelente experiencia de principio a fin." },
];
