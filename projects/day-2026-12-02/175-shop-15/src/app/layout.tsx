import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "아트 프린트 상점",
  description: "아트 프린트 상품과 작가 정보를 소개하고, 작품 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 주문을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
