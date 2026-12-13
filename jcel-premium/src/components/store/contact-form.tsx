"use client";

import { whatsappMessages } from "@/utils/whatsapp";
import { FormEvent, useState } from "react";

export function ContactForm() {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [message, setMessage] = useState("");

  const submitToWhatsapp = (event: FormEvent) => {
    event.preventDefault();
    const finalName = name.trim() || "Cliente";
    const finalPhone = phone.trim() || "Sin teléfono";
    const finalMessage = message.trim() || "Quiero información general.";
    window.open(
      whatsappMessages.formulario(finalName, finalPhone, finalMessage),
      "_blank",
      "noopener,noreferrer"
    );
  };

  return (
    <form
      onSubmit={submitToWhatsapp}
      className="rounded-3xl border border-white/10 bg-white/5 p-6 backdrop-blur-xl"
    >
      <h4 className="text-xl font-semibold">Formulario rápido</h4>
      <div className="mt-4 grid gap-3">
        <input
          value={name}
          onChange={(event) => setName(event.target.value)}
          className="rounded-xl bg-black/30 p-3 outline-none ring-1 ring-white/15 focus:ring-cyan-300"
          placeholder="Nombre"
        />
        <input
          value={phone}
          onChange={(event) => setPhone(event.target.value)}
          className="rounded-xl bg-black/30 p-3 outline-none ring-1 ring-white/15 focus:ring-cyan-300"
          placeholder="WhatsApp"
        />
        <textarea
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          className="h-28 rounded-xl bg-black/30 p-3 outline-none ring-1 ring-white/15 focus:ring-cyan-300"
          placeholder="Cuéntanos qué necesitas"
        />
        <button
          type="submit"
          className="rounded-full bg-cyan-400 px-4 py-3 text-center font-semibold text-black"
        >
          Enviar por WhatsApp
        </button>
      </div>
    </form>
  );
}

