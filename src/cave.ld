SECTIONS {
  . = 0x004C0EC4; .text : { *(.text) }
  ASSERT(. <= 0x004C1000, "cave .text overflows the .text page padding")
  . = 0x005BE900; .ffdata : { *(.ffdata) }
  ASSERT(. <= 0x005BF000, "cave table overflows the .rodata page padding")
}
