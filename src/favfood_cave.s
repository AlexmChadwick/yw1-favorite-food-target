@ Yo-Kai Watch 1 (US v1.2, 0004000000167700) - "favorite food on target" code hook.
@
@ Extends XQ native op15401 (handler 0x003EF908: unitIdx -> BaseID) with a
@ 2-argument form used only by the modded BattleMenuTarget script:
@     op15401(unitIdx, FF_MAGIC + 0)  -> FavoriteFoodItemType (0 = none / hidden / gated)
@     op15401(unitIdx, FF_MAGIC + 1)  -> ff_foodtag atlas X in pixels (callout cell) for that food
@     op15401(unitIdx, FF_MAGIC + 2)  -> ff_foodtag atlas Y in pixels (callout cell) for that food
@ Any other call (argc < 2, or a 2nd argument that is not one of the magic
@ values) is forwarded untouched to the stock handler, registers intact.
@
@ Installed by repointing the native-table literal at 0x00497460
@ (stock value 0x003EF908, loaded by `ldr r2,[pc,#0xac0]` @ 0x00496998).
@ Code lives in the zero padding after .text (0x004C0EC4..0x004C1000, 0x13C bytes);
@ its lookup table lives in the zero padding after .rodata (0x005BE900.., read-only).

        .syntax unified
        .arm
        .text
        .global ff_handler

        .equ STOCK_15401,   0x003EF908
        .equ GET_ARG_INT,   0x00301C04      @ int  GetArgInt(arg*, ctx)
        .equ SET_RET_INT,   0x00336DA4      @ int  SetRetInt(ret*, int) -> 1
        .equ BTL_UNITS,     0x002AD3A4      @ unit* Units(battleMgr)  ([r0]+0x118)
        .equ UNIT_BASEINFO, 0x0029D8F4      @ baseinfo* (unit->charaId @+0x1A0)
        .equ GET_YOKAI_INFO,0x002A2D64      @ info* (r0 ignored, r1 = BaseID)
        .equ P_BATTLE_MGR,  0x005C79E8
        .equ P_GAME_DATA,   0x005C7A40      @ [[.]+0x10]+0x58 = Watch rank (E=0,D=1,...)
        .equ UNIT_STRIDE,   0x2C8
        .equ MAX_UNITS,     12

ff_handler:
        cmp     r3, #2
        blt     STOCK_15401                 @ 0/1 args: stock path (tail call, regs untouched)
        push    {r0, r1, r2, r3, r4, r5, r6, r7, r8, lr}   @ 10 regs = 40 bytes: SP stays 8-byte aligned
        mov     r4, r0                      @ ret
        mov     r5, r1                      @ ctx
        mov     r6, r2                      @ args
        add     r0, r6, #8                  @ args[1]
        bl      GET_ARG_INT                 @ (r1 = ctx still)
        ldr     r1, lit_magic
        sub     r8, r0, r1                  @ mode = arg1 - FF_MAGIC
        cmp     r8, #2
        bhi     passthru                    @ unsigned: not 0..2 -> stock handler

        mov     r0, r6                      @ args[0] = unit index
        mov     r1, r5
        bl      GET_ARG_INT
        cmp     r0, #MAX_UNITS
        bhs     ret_zero                    @ unsigned bound check (also rejects -1)
        mov     r7, r0                      @ idx

        ldr     r0, lit_btlmgr
        ldr     r0, [r0]
        cmp     r0, #0
        beq     ret_zero
        ldr     r1, [r0]                    @ BTL_UNITS derefs [mgr]; guard it too
        cmp     r1, #0
        beq     ret_zero
        bl      BTL_UNITS
        ldr     r1, lit_stride
        mla     r0, r7, r1, r0              @ unit = units + idx*0x2C8
        ldr     r0, [r0, #0x1A0]
        bl      UNIT_BASEINFO
        cmp     r0, #0
        beq     ret_zero
        ldr     r1, [r0]                    @ BaseID (r0 is ignored by the wrapper)
        bl      GET_YOKAI_INFO
        cmp     r0, #0
        beq     ret_zero
        ldrb    r7, [r0, #0x1E]             @ FavoriteFoodItemType (u8 -> table index 0..255)

        @ ---- Watch Rank gate: rank byte >= min_rank (min_rank 0 = always on) ----
        ldr     r0, lit_gamedata
        ldr     r0, [r0]
        cmp     r0, #0
        beq     ret_zero
        ldr     r0, [r0, #0x10]
        cmp     r0, #0
        beq     ret_zero
        ldrb    r0, [r0, #0x58]
        ldr     r2, lit_table
        ldrb    r1, [r2, #256]              @ min_rank
        cmp     r0, r1
        blo     ret_zero

        ldrb    r0, [r2, r7]                @ (row<<4)|col, 0xFF = no icon
        cmp     r0, #0xFF
        beq     ret_zero
        cmp     r8, #1
        moveq   r1, r0, lsl #28
        moveq   r1, r1, lsr #23             @ col*32
        beq     set_ret
        cmp     r8, #2
        moveq   r1, r0, lsr #4
        moveq   r1, r1, lsl #5              @ row*32
        movne   r1, r7                      @ mode 0: the food type itself
        b       set_ret
ret_zero:
        mov     r1, #0
set_ret:
        mov     r0, r4
        bl      SET_RET_INT
        mov     r0, #1
        add     sp, sp, #16                 @ drop saved r0-r3
        pop     {r4, r5, r6, r7, r8, pc}

passthru:
        pop     {r0, r1, r2, r3, r4, r5, r6, r7, r8, lr}
        b       STOCK_15401

        .align 2
lit_magic:    .word 0x7F00D000              @ FF_MAGIC (must match the script patch)
lit_btlmgr:   .word P_BATTLE_MGR
lit_gamedata: .word P_GAME_DATA
lit_stride:   .word UNIT_STRIDE
lit_table:    .word ff_table
ff_text_end:

        .section .ffdata, "a"
@ 256-entry table indexed by FavoriteFoodItemType: ff_foodtag.xi callout cell (row<<4)|col
@ on the 32-px grid (generated from src/make_foodtag.py CELLS; build.py cross-checks it)
ff_table:
        .byte 0xFF                          @ 0  none
        .byte 0x04                          @ 1  Rice Balls   - YW2 "Rice Ball"    (4,0)
        .byte 0x10                          @ 2  Bread        - YW2 "Bread"        (0,1)
        .byte 0x14                          @ 3  Candy        - YW2 "Candy"        (4,1)
        .byte 0x20                          @ 4  Milk         - YW2 "Milk"         (0,2)
        .byte 0x24                          @ 5  Juice        - YW2 "Juice"        (4,2)
        .byte 0x30                          @ 6  Hamburgers   - YW2 "Hamburger"    (0,3)
        .byte 0xFF                          @ 7  (unused)
        .byte 0x34                          @ 8  Ramen        - YW2 "Ramen"        (4,3)
        .byte 0xFF                          @ 9  (unused)
        .byte 0x40                          @ 10 Chinese Food - YW2 "Chinese Food" (0,4)
        .byte 0xFF                          @ 11 (unused)
        .byte 0x44                          @ 12 Vegetables   - YW2 "Veggies"      (4,4)
        .byte 0x50                          @ 13 Meat         - YW2 "Meat"         (0,5)
        .byte 0x54                          @ 14 Seafood      - YW2 "Seafood"      (4,5)
        .fill 241, 1, 0xFF                  @ 15..255 (unused)
min_rank:                                   @ = ff_table + 256
        .byte 1                             @ RANK GATE: 1 = Watch Rank D (YW2 style), 0 = always on
        .align 2
ff_data_end:
