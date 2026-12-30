from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SeccionCrear(BaseModel):
    slug: str | None = None
    tipo: str = "texto"
    titulo: str = ""
    subtitulo: str = ""
    texto: str = ""
    imagen_url: str | None = None
    datos: dict[str, Any] = Field(default_factory=dict)
    orden: int = 0
    visible: bool = True


class SeccionActualizar(SeccionCrear):
    pass


class SeccionRespuesta(SeccionCrear):
    model_config = ConfigDict(from_attributes=True)
    id: int


class ProductoCrear(BaseModel):
    slug: str
    nombre: str
    eslogan: str = ""
    descripcion: str = ""
    estado: str = "proximamente"
    caracteristicas: list[str] = Field(default_factory=list)
    imagen_url: str | None = None
    url: str | None = None
    muestra_planes: bool = False
    demo_url: str | None = None
    orden: int = 0
    visible: bool = True


class ProductoActualizar(ProductoCrear):
    pass


class ProductoRespuesta(ProductoCrear):
    model_config = ConfigDict(from_attributes=True)
    id: int


class LoginPeticion(BaseModel):
    usuario: str
    clave: str


class LoginRespuesta(BaseModel):
    access_token: str
    tipo_token: str = "bearer"


class ContactoPeticion(BaseModel):
    nombre: str
    correo: str
    mensaje: str
    sitio_web: str = ""


class ContactoRespuesta(BaseModel):
    estado: str
    id: int


class MensajeContactoRespuesta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nombre: str
    correo: str
    mensaje: str
    leido: bool
    creado_en: Any


class ChatbotPeticion(BaseModel):
    mensaje: str


class ChatbotRespuesta(BaseModel):
    respuesta: str
    sugerencias: list[str] = Field(default_factory=list)


class RespuestaChatbotAdmin(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    palabras_clave: str
    respuesta: str
    sugerencias: list[str] = Field(default_factory=list)
    orden: int
    activo: bool
    borrador_respuesta: str | None = None
    borrador_sugerencias: list[str] | None = None


class RespuestaChatbotGuardar(BaseModel):
    palabras_clave: str = ""
    respuesta: str = ""
    sugerencias: list[str] = Field(default_factory=list)
    orden: int = 0
    activo: bool = True
    borrador_respuesta: str | None = None
    borrador_sugerencias: list[str] | None = None


class ModuloCheckoutAdmin(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    codigo: str
    nombre: str
    descripcion: str
    precio_mensual_clp: int
    limite_estandar: int | None
    activo: bool
    orden: int


class ModuloCheckoutGuardar(BaseModel):
    codigo: str
    nombre: str
    descripcion: str = ""
    precio_mensual_clp: int = 0
    limite_estandar: int | None = Field(default=None, ge=0)
    activo: bool = True
    orden: int = 0


class RubroCheckoutAdmin(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    codigo: str
    nombre: str
    activo: bool
    orden: int


class RubroCheckoutGuardar(BaseModel):
    codigo: str
    nombre: str
    activo: bool = True
    orden: int = 0


class NecesidadCheckoutAdmin(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    codigo: str
    etiqueta: str
    ayuda: str
    modulos: list[str] = Field(default_factory=list)
    activo: bool
    orden: int


class NecesidadCheckoutGuardar(BaseModel):
    codigo: str
    etiqueta: str
    ayuda: str = ""
    modulos: list[str] = Field(default_factory=list)
    activo: bool = True
    orden: int = 0


class PlanSimularPeticion(BaseModel):
    """Selección del motor de planes (proxy a Calenzia /publico/planes/simular)."""

    plan_codigo: str | None = Field(default=None, max_length=20)
    addons: list[str] = Field(default_factory=list)
    nro_trabajadores: int = Field(ge=1, le=5000)
    periodicidad_codigo: str = Field(default="mensual", max_length=20)
    pais_iso: str = Field(default="CL", min_length=2, max_length=2)


class CompraPeticion(BaseModel):
    slug: str
    nombre_empresa: str
    # Default para el checkout liviano: si el form no pregunta, es una empresa.
    tipo_entidad: str = "empresa"
    rubro_codigo: str
    pais: str = "CL"
    equipo_personas: str | None = Field(default=None, max_length=60)
    admin_nombre: str
    admin_correo: str
    admin_telefono: str | None = None
    id_fiscal: str | None = Field(default=None, max_length=50)
    necesidades: list[str] = Field(default_factory=list)
    modulos_extra: list[str] = Field(default_factory=list)
    edicion: str = "comunicacion"
    nro_trabajadores: int | None = Field(default=None, ge=1, le=5000)
    respuestas: dict[str, Any] = Field(default_factory=dict)
    # --- Selección del motor de planes (checkout nuevo, aditivo) ---
    # Si el cliente envía alguna de estas claves, se usa el modelo de planes
    # (precio por motor); si no, se conserva el flujo legacy edicion+módulos.
    plan_codigo: str | None = Field(default=None, max_length=20)
    periodicidad_codigo: str = Field(default="mensual", max_length=20)
    addons: list[str] = Field(default_factory=list)


class CompraRespuesta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    codigo: str
    estado: str
    datos: dict[str, Any]
    modulos: list[dict[str, Any]]
    total_clp: int
    respuesta_webhook: str | None
    creado_en: Any
    actualizado_en: Any


class MetodoPagoAdmin(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    tipo: str
    nombre: str
    instrucciones_publicas: str
    datos_privados: str | None
    activo: bool
    orden: int


class MetodoPagoGuardar(BaseModel):
    tipo: str
    nombre: str
    instrucciones_publicas: str = ""
    datos_privados: str | None = None
    activo: bool = True
    orden: int = 0


class MetodoPagoPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    tipo: str
    nombre: str
    instrucciones_publicas: str
    orden: int


class SolicitudBetaPeticion(BaseModel):
    nombre: str
    negocio: str
    rubro: str
    comuna: str
    correo: str
    telefono: str
    personas_atienden: int = Field(ge=1, le=5000)
    usa_whatsapp: bool = False
    # Honeypot invisible: si viene con texto, se descarta sin guardar.
    sitio_web: str = ""


class SolicitudBetaRespuesta(BaseModel):
    estado: str
    id: int


class SolicitudBetaAdmin(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nombre: str
    negocio: str
    rubro: str
    comuna: str
    correo: str
    telefono: str
    personas_atienden: int
    usa_whatsapp: bool
    leido: bool
    creado_en: Any


class ContenidoProductoAdmin(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    producto_slug: str
    estado: str
    borrador: dict[str, Any]
    publicado: dict[str, Any] | None
    actualizado_en: Any


class ContenidoProductoGuardar(BaseModel):
    borrador: dict[str, Any]
