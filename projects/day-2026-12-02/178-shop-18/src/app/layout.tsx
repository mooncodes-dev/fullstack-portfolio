import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "가구 소품 상점",
  description: "가구 소품 상품과 배치 팁을 소개하고, 상품 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 주문을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
