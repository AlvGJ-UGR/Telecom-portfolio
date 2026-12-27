"""
sdr — Cadena de recepción SDR (Proyecto 03, Fase G).

Paquete de preparación de software para la recepción de satélites
meteorológicos en la banda de 137 MHz (APT histórico / LRPT operativo):

  frequency_table:     perfiles de servicio (frecuencias, modulación, estado)
                       con trazabilidad del origen de cada dato
  doppler_schedule:    generador de horarios Doppler reutilizando el motor
                       orbital del proyecto (gui.skyfield_tracker, SGP4)
  reception_chain_design.md: documento de diseño de la cadena de recepción

El paquete es independiente del hardware: todo es headless-testable.
"""

__version__ = "0.1.0"