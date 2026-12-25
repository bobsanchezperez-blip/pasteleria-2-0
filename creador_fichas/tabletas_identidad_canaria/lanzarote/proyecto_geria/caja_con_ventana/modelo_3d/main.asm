partdown 3
assembly "Caja con ventana para la tableta La Geria" {
  use caja = part("caja.part")
  use ventana = part("ventana.part")
  use tableta = part("tableta.part")
  use sello = part("sello.part")
  use envoltorio = part("envoltorio.part")

  joint film_in = fixed(caja.origin, ventana.origin, same_way: true)
  joint tablet_in = fixed(caja.origin, tableta.origin, same_way: true)
  joint wrap_in = fixed(caja.origin, envoltorio.origin, same_way: true)
  joint seal_on = fixed(caja.origin, sello.origin, same_way: true)
}
