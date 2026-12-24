@ Variable-width text engine for Summoner's Lineage.
@ Assembled by tools/thumb.py over the original glyph blitter (0x080049A0,
@ 0x404 bytes, which this replaces).  Symbols FONT, SMALL, WIDTHS, EXPAND and MACROS
@ point at tables the build appends to the ROM; see docs/engine.md.
@
@ Character codes: < CODES are glyphs, 0xExxx is a macro (index into MACROS,
@ expanded one level deep), 0xFF70 is a newline, 0 ends the string.

@ draw_glyph(r0 surface, r1 x, r2 y, r3 code, [sp] colour)
@ surface: +0 and +0x14 are added to the VRAM base, +0x10 is the width in pixels
draw_glyph:
    push {r4-r7,lr}
    mov r4, r8
    mov r5, r9
    mov r6, r10
    mov r7, r11
    push {r4-r7}
    cmp r3, #0
    beq dg_ret
    ldr r4, =CODES
    cmp r3, r4
    bhs dg_ret
    ldr r4, [sp, #36]
    lsl r4, r4, #28
    lsr r4, r4, #28
    mov r10, r4
    lsl r5, r3, #1
    add r5, r3
    lsl r5, r5, #3
    ldr r4, [sp, #36]
    lsr r4, r4, #8          @ colour bit 8 selects the 8-row letters
    beq dg_font
    ldr r4, =SMALL
    b dg_base
dg_font:
    ldr r4, =FONT
dg_base:
    add r5, r4
    lsl r1, r1, #24
    lsr r1, r1, #24
    lsl r2, r2, #24
    lsr r2, r2, #24
    lsr r4, r1, #3
    mov r8, r4
    mov r3, #7
    and r1, r3
    mov r6, #8
    sub r6, r6, r1
    mov r9, r6              @ left shift that puts the glyph in a 24-bit row
    ldr r6, [r0]
    ldr r7, [r0, #0x14]
    add r6, r7
    ldr r7, =0x06000020
    add r6, r7
    lsl r4, r4, #5
    add r6, r4
    mov r4, #0x10
    ldrsh r7, [r0, r4]
    lsr r4, r7, #3
    mov r3, r8
    sub r4, r4, r3
    mov r8, r4              @ tile columns left on this surface
    cmp r4, #0
    ble dg_ret
    mov r0, #12
    mov r11, r0
dg_row:
    ldrh r4, [r5]
    add r5, #2
    mov r3, r9
    lsl r4, r3
    beq dg_next
    lsr r3, r2, #3
    mul r3, r7
    lsl r3, r3, #2
    add r3, r6
    mov r0, #7
    and r0, r2
    lsl r0, r0, #2
    add r3, r0
    mov r1, r8
    mov r12, r1
    lsl r4, r4, #8
dg_tile:
    lsr r0, r4, #24
    beq dg_skip
    lsl r0, r0, #2
    ldr r1, =EXPAND
    ldr r0, [r1, r0]
    mov r1, r10
    mul r0, r1
    ldr r1, [r3]
    orr r0, r1
    str r0, [r3]
dg_skip:
    add r3, #32
    mov r1, r12
    sub r1, #1
    mov r12, r1
    beq dg_next
    lsl r4, r4, #8
    bne dg_tile
dg_next:
    add r2, #1
    mov r0, r11
    sub r0, #1
    mov r11, r0
    bne dg_row
dg_ret:
    pop {r4-r7}
    mov r8, r4
    mov r9, r5
    mov r10, r6
    mov r11, r7
    pop {r4-r7}
    pop {r0}
    bx r0
    .pool

@ next(): r3 = next character of r5, r6 = where to resume after a macro (0 = none)
next:
    ldrh r3, [r5]
    add r5, #2
    cmp r3, #0
    beq nx_end
    lsr r0, r3, #12
    cmp r0, #14
    bne nx_ret
    mov r6, r5
    lsl r3, r3, #20
    lsr r3, r3, #18
    ldr r0, =MACROS
    ldr r5, [r0, r3]
    b next
nx_end:
    cmp r6, #0
    beq nx_ret
    mov r5, r6
    mov r6, #0
    b next
nx_ret:
    bx lr

@ advance(r0 code) -> r0 pixels
advance:
    ldr r1, =CODES
    cmp r0, r1
    bhs ad_zero
    ldr r1, =WIDTHS
    ldrb r0, [r1, r0]
    bx lr
ad_zero:
    mov r0, #0
    bx lr

@ text_core(r0 surface, r1 x, r2 y, r3 string, [sp] colour, [sp+4] max characters)
text_core:
    push {r4-r7,lr}
    sub sp, #20
    str r0, [sp, #4]
    str r1, [sp, #8]
    str r2, [sp, #12]
    mov r4, r1
    mov r5, r3
    mov r6, #0
    ldr r0, [sp, #40]
    str r0, [sp]
    ldr r0, [sp, #44]
    str r0, [sp, #16]
tc_loop:
    ldr r0, [sp, #16]
    sub r0, #1
    bmi tc_done
    str r0, [sp, #16]
    bl next
    cmp r3, #0
    beq tc_done
    ldr r0, =0xFF70
    cmp r3, r0
    bne tc_glyph
    ldr r4, [sp, #8]
    ldr r0, [sp, #12]
    add r0, #12
    str r0, [sp, #12]
    b tc_loop
tc_glyph:
    mov r7, r3
    ldr r0, [sp, #4]
    mov r1, r4
    ldr r2, [sp, #12]
    bl draw_glyph
    mov r0, r7
    bl advance
    add r4, r0
    b tc_loop
tc_done:
    add sp, #20
    pop {r4-r7}
    pop {r0}
    bx r0
    .pool

@ width(r0 string) -> r0 pixels of the first line
width:
    push {r4-r7,lr}
    mov r5, r0
    mov r6, #0
    mov r4, #0
wd_loop:
    bl next
    cmp r3, #0
    beq wd_done
    mov r0, r3
    bl advance
    add r4, r0
    b wd_loop
wd_done:
    mov r0, r4
    pop {r4-r7}
    pop {r1}
    bx r1

@ cells(r0 string) -> number of 12-pixel sprite cells
cells:
    push {lr}
    bl width
    add r0, #11
    mov r1, #0
ce_loop:
    sub r0, #12
    bmi ce_done
    add r1, #1
    b ce_loop
ce_done:
    mov r0, r1
    pop {r1}
    bx r1

@ xstrlen(r0 string) -> characters after macro expansion
xstrlen:
    push {r4-r6,lr}
    mov r5, r0
    mov r6, #0
    mov r4, #0
xl_loop:
    bl next
    cmp r3, #0
    beq xl_done
    add r4, #1
    b xl_loop
xl_done:
    mov r0, r4
    pop {r4-r6}
    pop {r1}
    bx r1

@ xstrcat(r0 dest, r1 source): append with macros expanded
xstrcat:
    push {r4-r6,lr}
    mov r4, r0
    mov r5, r1
    mov r6, #0
xc_find:
    ldrh r0, [r4]
    cmp r0, #0
    beq xc_copy
    add r4, #2
    b xc_find
xc_copy:
    bl next
    strh r3, [r4]
    add r4, #2
    cmp r3, #0
    bne xc_copy
    pop {r4-r6}
    pop {r1}
    bx r1

@ emit: message formatter hook. r1 = r2 = code, r5 = output pointer.
@ Returns Z set for 0xFF04 (handled by the caller); otherwise appends the code.
emit:
    ldr r0, =0xFF04
    cmp r1, r0
    beq em_ret
    push {r4,r6,lr}
    mov r4, r5
    lsr r0, r2, #12
    cmp r0, #14
    bne em_plain
    lsl r2, r2, #20
    lsr r2, r2, #18
    ldr r0, =MACROS
    ldr r5, [r0, r2]
em_loop:
    ldrh r0, [r5]
    cmp r0, #0
    beq em_done
    strh r0, [r4]
    add r5, #2
    add r4, #2
    b em_loop
em_plain:
    strh r2, [r4]
    add r4, #2
em_done:
    mov r5, r4
    pop {r4,r6}
    pop {r0}
    mov lr, r0
    mov r0, #1
    cmp r0, #0
em_ret:
    bx lr
    .pool

@ type_advance: typewriter hook, r4 = message window
type_advance:
    push {lr}
    ldr r0, [r4, #0x14]
    ldrh r0, [r0]
    bl advance
    ldrh r1, [r4, #0x20]
    add r0, r1
    strh r0, [r4, #0x20]
    pop {r1}
    bx r1

@ slice(r1 cell, r3 string) -> r0 = 12x12 bitmap of that cell. Keeps r2.
slice:
    push {r2,r4-r7,lr}
    mov r5, r3
    mov r6, #0
    lsl r4, r1, #1
    add r4, r1
    lsl r4, r4, #2
    neg r4, r4              @ x of the current glyph relative to the cell
    ldr r0, =GLYPHBUF
    mov r1, #0
    mov r2, #24
sl_clear:
    sub r2, #4
    str r1, [r0, r2]
    bne sl_clear
sl_loop:
    bl next
    cmp r3, #0
    beq sl_done
    cmp r4, #12
    bge sl_done
    mov r0, r4
    add r0, #16
    ble sl_skip
    ldr r0, =CODES
    cmp r3, r0
    bhs sl_skip
    mov r7, r3
    lsl r1, r3, #1
    add r1, r3
    lsl r1, r1, #3
    ldr r0, =FONT
    add r1, r0
    mov r2, #0
sl_row:
    ldrh r0, [r1, r2]
    lsl r0, r0, #16         @ bit 31 = leftmost pixel
    cmp r4, #0
    blt sl_left
    lsr r0, r4
    b sl_put
sl_left:
    neg r3, r4
    lsl r0, r3
sl_put:
    lsr r0, r0, #20
    lsl r0, r0, #4
    ldr r3, =GLYPHBUF
    push {r1}
    ldrh r1, [r3, r2]
    orr r0, r1
    strh r0, [r3, r2]
    pop {r1}
    add r2, #2
    cmp r2, #24
    bne sl_row
    mov r3, r7
sl_skip:
    mov r0, r3
    bl advance
    add r4, r0
    b sl_loop
sl_done:
    ldr r0, =GLYPHBUF
    pop {r2,r4-r7}
    pop {r1}
    bx r1
    .pool

@ wrap(r0 source, r1 dest, r2 columns of 12 pixels): copy, breaking at spaces
wrap:
    push {r4-r7,lr}
    sub sp, #12
    mov r5, r0
    mov r7, r1
    mov r6, #0
    lsl r0, r2, #1
    add r0, r2
    lsl r0, r0, #2
    str r0, [sp]            @ limit
    mov r4, #0              @ width of the current line
    str r4, [sp, #4]        @ last space
wr_loop:
    bl next
    strh r3, [r7]
    cmp r3, #0
    beq wr_done
    ldr r0, =0xFF70
    cmp r3, r0
    beq wr_line
    ldr r0, =SPACE
    cmp r3, r0
    bne wr_width
    str r7, [sp, #4]
    str r4, [sp, #8]
wr_width:
    mov r0, r3
    bl advance
    add r4, r0
    add r7, #2
    ldr r0, [sp]
    cmp r4, r0
    ble wr_loop
    ldr r1, [sp, #4]
    cmp r1, #0
    beq wr_loop
    ldr r0, =0xFF70
    strh r0, [r1]
    ldr r0, [sp, #8]
    sub r4, r4, r0
    mov r0, #0
    str r0, [sp, #4]
    b wr_loop
wr_line:
    add r7, #2
    mov r4, #0
    str r4, [sp, #4]
    b wr_loop
wr_done:
    add sp, #12
    pop {r4-r7}
    pop {r0}
    bx r0
    .pool
