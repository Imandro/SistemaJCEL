export type Category =
  | "iPhone"
  | "Samsung"
  | "Xiaomi"
  | "Motorola"
  | "Tecno"
  | "Infinix"
  | "Google Pixel";

export interface Product {
  id: string;
  name: string;
  category: Category;
  image: string;
  specs: string[];
  options: string[];
  description: string;
}

export interface Accessory {
  id: string;
  name: string;
  image: string;
  description: string;
}

export interface Service {
  id: string;
  title: string;
  description: string;
  whatsappType: "reparacion" | "disponibilidad";
}

export interface CartItem {
  id: string;
  name: string;
  type: "producto" | "accesorio";
  quantity: number;
}
