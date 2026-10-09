import { Suspense, useEffect, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Float } from "@react-three/drei";
import * as THREE from "three";

function Knot() {
  const ref = useRef<THREE.Mesh>(null);
  useFrame((state, delta) => {
    if (ref.current) {
      ref.current.rotation.x += delta * 0.12;
      ref.current.rotation.y += delta * 0.18;
      const s = 1 + Math.sin(state.clock.elapsedTime * 0.6) * 0.03;
      ref.current.scale.setScalar(s);
    }
  });
  return (
    <Float speed={1.2} rotationIntensity={0.4} floatIntensity={0.9}>
      <mesh ref={ref}>
        <torusKnotGeometry args={[1.05, 0.32, 140, 20]} />
        <meshStandardMaterial color="#1D4ED8" roughness={0.35} metalness={0.15} />
      </mesh>
    </Float>
  );
}

export function Ambient3D({ className = "" }: { className?: string }) {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const fn = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener("change", fn);
    return () => mq.removeEventListener("change", fn);
  }, []);

  if (reduced) {
    return (
      <div className={className} aria-hidden="true">
        <svg viewBox="0 0 200 200" className="h-full w-full opacity-20">
          <circle cx="100" cy="100" r="60" fill="none" stroke="#1D4ED8" strokeWidth="2" />
          <circle cx="100" cy="100" r="38" fill="none" stroke="#111210" strokeWidth="1.5" />
        </svg>
      </div>
    );
  }

  return (
    <div className={className} aria-hidden="true">
      <Canvas camera={{ position: [0, 0, 4.2], fov: 45 }} dpr={[1, 1.75]} gl={{ antialias: true, alpha: true }}>
        <ambientLight intensity={0.7} />
        <directionalLight position={[4, 5, 6]} intensity={1.1} />
        <directionalLight position={[-5, -3, 2]} intensity={0.3} />
        <Suspense fallback={null}>
          <Knot />
        </Suspense>
      </Canvas>
    </div>
  );
}
