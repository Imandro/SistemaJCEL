import { CartItem } from "@/types/store";

const WHATSAPP_NUMBER =
  process.env.NEXT_PUBLIC_WHATSAPP_NUMBER?.replace(/\D/g, "") || "87466772";

const buildLink = (text: string) =>
  `https://wa.me/${WHATSAPP_NUMBER}?text=${encodeURIComponent(text)}`;

export const whatsappMessages = {
  producto: (name?: string) =>
    buildLink(`Hola JCEL, quiero información sobre ${name ?? "este producto"}.`),
  reparacion: () => buildLink("Hola JCEL, deseo reparar mi teléfono."),
  disponibilidad: () => buildLink("Hola JCEL, quiero consultar disponibilidad."),
  pedido: (items: CartItem[]) => {
    const lines = items.map((item) => `- ${item.name} x${item.quantity}`).join("\n");
    return buildLink(
      `Hola JCEL, quiero realizar este pedido:\n${lines || "- Sin productos"}`
    );
  },
  formulario: (name: string, phone: string, message: string) =>
    buildLink(
      `Hola JCEL, soy ${name}. Mi número es ${phone}. Te contacto por: ${message}`
    ),
};

