// Draw only during the reveal and pointer interaction. The SVG remains the fallback.
const host = document.getElementById("emblem");
const canvas = document.createElement("canvas");
canvas.width = canvas.height = 190 * Math.min(devicePixelRatio,2);
const gl = canvas.getContext("webgl",{alpha:true,antialias:true});
if (gl) setup();

function setup(){
  const program=gl.createProgram();
  function compile(type,source){
    const shader=gl.createShader(type);
    gl.shaderSource(shader,source);
    gl.compileShader(shader);
    gl.attachShader(program,shader);
    gl.deleteShader(shader);
  }
  compile(gl.VERTEX_SHADER,`
    attribute vec3 position;
    uniform vec2 tilt;
    varying vec3 point;
    void main(){
      point=position;
      vec2 c=cos(tilt),s=sin(tilt);
      vec3 p=position;
      p.xz=mat2(c.x,s.x,-s.x,c.x)*p.xz;
      p.yz=mat2(c.y,s.y,-s.y,c.y)*p.yz;
      gl_Position=vec4(p*.51,1.);
    }`);
  compile(gl.FRAGMENT_SHADER,`
    precision mediump float;
    varying vec3 point;
    void main(){
      vec3 a=abs(point);
      vec3 n=normalize(sign(point)*max(a-.85,0.));
      float light=.55+.4*dot(n,normalize(vec3(-.7,1.,-.35)));
      vec3 base=vec3(.06,.68,.64);
      if(a.x<.17 && (a.y>.999 || a.z>.999))base=vec3(.79,.93,.89);
      gl_FragColor=vec4(base*light+.16*pow(light,6.),1.);
    }`);
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))return;
  gl.useProgram(program);
  const vertices=[];
  for(let axis=0;axis<3;axis++){
    for(const side of [-1,1]){
      for(const [x,y] of [[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]]){
        const vertex=[0,0,0];
        vertex[axis]=side;
        vertex[(axis+1)%3]=x;
        vertex[(axis+2)%3]=y;
        vertices.push(...vertex);
      }
    }
  }
  const buffer=gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
  gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.STATIC_DRAW);
  const attribute=gl.getAttribLocation(program,"position");
  gl.enableVertexAttribArray(attribute);
  gl.vertexAttribPointer(attribute,3,gl.FLOAT,false,0,0);
  gl.enable(gl.DEPTH_TEST);
  const tilt=gl.getUniformLocation(program,"tilt");
  let x=-.8,y=.1,targetX=.65,targetY=.46,active=false,frame;
  function draw(){
    cancelAnimationFrame(frame);
    if(!active||document.hidden)return;
    x+=(targetX-x)*.13;
    y+=(targetY-y)*.13;
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.uniform2f(tilt,x,y);
    gl.drawArrays(gl.TRIANGLES,0,36);
    if(Math.abs(targetX-x)+Math.abs(targetY-y)>.001)frame=requestAnimationFrame(draw);
  }
  host.append(canvas);
  const observer=new IntersectionObserver(([entry])=>{active=entry.isIntersecting;draw();});
  observer.observe(host);
  host.onpointermove=event=>{
    const box=host.getBoundingClientRect();
    targetX=.3+.8*(event.clientX-box.left)/box.width;
    targetY=.18+.65*(event.clientY-box.top)/box.height;
    draw();
  };
  host.onpointerleave=()=>{targetX=.65;targetY=.46;draw();};
  document.addEventListener("visibilitychange",draw);
  window.addEventListener("pagehide",event=>{
    if(event.persisted)return;
    observer.disconnect();
    cancelAnimationFrame(frame);
    gl.deleteBuffer(buffer);
    gl.deleteProgram(program);
  });
}
