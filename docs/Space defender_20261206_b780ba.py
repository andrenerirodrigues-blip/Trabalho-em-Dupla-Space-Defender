# Execute no editor de texto do UPBGE 0.44 (Blender 4.4.3)
import bpy, os, math
from mathutils import Vector
import random
from pathlib import Path

# Limpa a cena
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene

# ---------------------------------------------------------
# CORREÇÃO 1: O UPBGE 0.44 não usa mais 'BLENDER_GAME'.
# O motor padrão agora é o EEVEE (BLENDER_EEVEE_NEXT).
# ---------------------------------------------------------
try:
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
except TypeError:
    # Fallback caso esteja em uma versão ligeiramente diferente
    pass

scene.render.resolution_x = 960
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100

# Função de material
def mat(name, c):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*c, 1)
    m.use_nodes = True
    bs = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bs:
        bs.inputs['Base Color'].default_value = (*c, 1)
        emit_socket = bs.inputs.get('Emission Color') or bs.inputs.get('Emission')
        if emit_socket:
            emit_socket.default_value = (*c, 1)
        bs.inputs['Emission Strength'].default_value = 0.45
    return m

blue = mat('Azul', (0.05, .5, 1))
orange = mat('Laranja', (1, .25, .04))
rock = mat('Meteoro', (.55, .32, .18))
dark = mat('Espaco', (.015, .025, .07))
white = mat('Estrelas', (.8, .9, 1))

def mesh(name, verts, faces, material):
    m = bpy.data.meshes.new(name)
    m.from_pydata(verts, [], faces)
    m.update()
    o = bpy.data.objects.new(name, m)
    scene.collection.objects.link(o)
    o.data.materials.append(material)
    return o

# Cria a nave
ship = mesh('Nave', [(0,1,0), (-.8,-.7,0), (0,-.35,.15), (.8,-.7,0), (0,0,.45)],
            [(0,1,4), (1,2,4), (2,3,4), (3,0,4), (0,3,2,1)], blue)
ship.location = (0, -5, 0)

random.seed(12)

# Cria meteoros
for i in range(7):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.55, location=(random.uniform(-6,6), 7+i*2, 0))
    o = bpy.context.object
    o.name = f'Meteoro{i}'
    o.data.materials.append(rock)

# Cria tiros
for i in range(12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=.12, location=(0,-30,0))
    o = bpy.context.object
    o.name = f'Tiro{i}'
    o.scale = (.65, 2, 1)
    o.data.materials.append(orange)

# Plano de fundo
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-1))
bpy.context.object.data.materials.append(dark)

# Estrelas
for i in range(65):
    x, y = random.uniform(-8,8), random.uniform(-7,7)
    r = random.uniform(.015, .045)
    mesh('Estrela', [(x-r, y-r, -.9), (x+r, y-r, -.9), (x+r, y+r, -.9), (x-r, y+r, -.9)], [(0,1,2,3)], white)

# Câmera
bpy.ops.object.camera_add(location=(0,0,20))
cam = bpy.context.object
cam.rotation_euler = (0,0,0)
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 17
scene.camera = cam

# Luz
bpy.ops.object.light_add(type='SUN', location=(0,0,8))
bpy.context.object.rotation_euler = (.3, -.4, 0)
bpy.context.object.data.energy = 3

# HUD e Mensagem
for name, loc, size in [('HUD', (-7.4, 5.3, .8), .36), ('Mensagem', (-6.5, 0, .8), .48)]:
    bpy.ops.object.text_add(location=loc)
    o = bpy.context.object
    o.name = name
    o.data.body = 'SPACE DEFENDER'
    o.data.size = size
    o.data.materials.append(white)

# ---------------------------------------------------------
# CORREÇÃO 2: Criação direta dos Logic Bricks na API.
# O bpy.ops.logic.sensor_add estava falhando silenciosamente.
# ---------------------------------------------------------
script_text = bpy.data.texts.get('game.py') or bpy.data.texts.new('game.py')
script_text.clear()
script_text.write("""import bge, random, math
from bge import events
state=None

def tick(cont):
    global state
    sc=bge.logic.getCurrentScene(); objs=sc.objects; ship=cont.owner
    keys=bge.logic.keyboard.inputs
    def held(k): return bool(keys[k].active)
    def pressed(k): return bool(keys[k].activated)
    def reset():
        ship.worldPosition=(0,-5,0)
        for i in range(7): objs['Meteoro'+str(i)].worldPosition=(random.uniform(-6.5,6.5),7+i*2,0)
        for i in range(12): objs['Tiro'+str(i)].worldPosition=(0,-30,0)
        return dict(score=0,lives=3,cool=0,inv=0,mode='play')
    
    if state is None: 
        state=reset(); state['mode']='menu'
    
    hud=objs['HUD']; msg=objs['Mensagem']
    
    if state['mode']!='play':
        msg.text='SPACE DEFENDER\\nENTER para jogar\\nA/D ou setas | ESPACO' if state['mode']=='menu' else 'FIM DE JOGO - '+str(state['score'])+' pontos\\nENTER para reiniciar'
        if pressed(events.ENTERKEY): state=reset()
        return
    
    msg.text=''; dt=1/60
    p=ship.worldPosition
    p.x=max(-7,min(7,p.x+8*dt*(int(held(events.RIGHTARROWKEY) or held(events.DKEY))-int(held(events.LEFTARROWKEY) or held(events.AKEY)))))
    ship.worldPosition=p
    state['cool']=max(0,state['cool']-dt); state['inv']=max(0,state['inv']-dt)
    
    if held(events.SPACEKEY) and state['cool']==0:
        for i in range(12):
            t=objs['Tiro'+str(i)]
            if t.worldPosition.y < -20:
                t.worldPosition=(p.x,p.y+.8,0); state['cool']=.18; break
    
    for i in range(12):
        t=objs['Tiro'+str(i)]; q=t.worldPosition
        if q.y>-20:
            q.y+=13*dt; t.worldPosition=q if q.y<8 else (0,-30,0)
    
    for i in range(7):
        m=objs['Meteoro'+str(i)]; q=m.worldPosition; q.y-=(2.5+min(4,state['score']/150))*dt; m.worldPosition=q; m.applyRotation((.01,.02,.015),True)
        hit=False
        for j in range(12):
            t=objs['Tiro'+str(j)]
            if (t.worldPosition-q).length<.7:
                t.worldPosition=(0,-30,0); state['score']+=10; hit=True; break
        if not hit and (p-q).length<1 and state['inv']==0:
            state['lives']-=1; state['inv']=1.2; hit=True
        if hit or q.y<-7: m.worldPosition=(random.uniform(-6.5,6.5),random.uniform(7,12),0)
    
    hud.text='SPACE DEFENDER     PONTOS: %d     VIDAS: %d'%(state['score'],state['lives'])
    if state['lives']<=0: state['mode']='end'
""")

bpy.context.view_layer.objects.active = ship
bpy.ops.object.select_all(action='DESELECT')
ship.select_set(True)

# Cria a lógica programaticamente (evita falhas do bpy.ops.logic)
if not ship.game:
    ship.game = bpy.data.game.objects.new('Nave_Game')

if 'Loop' not in ship.game.sensors:
    sensor = ship.game.sensors.new('Loop', 'ALWAYS')
    sensor.use_pulse_true_level = True

if 'Jogo' not in ship.game.controllers:
    controller = ship.game.controllers.new('Jogo', 'PYTHON')
    controller.mode = 'MODULE'
    controller.module = 'game.tick'

if not ship.game.sensors['Loop'].linked_controllers:
    ship.game.sensors['Loop'].link(ship.game.controllers['Jogo'])

print('Projeto criado e lógica vinculada com sucesso!')

# Ajusta a visão para a câmera
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"

output = Path.home() / "Space_Defender_044_Fixed.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(output))
print("Arquivo salvo em:", output)