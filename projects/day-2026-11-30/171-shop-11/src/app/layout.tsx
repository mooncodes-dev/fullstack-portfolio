import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "인형 옷 상점",
  description: "인형 옷과 소품을 판매하고, 옷 이름으로 상품을 검색할 수 있다. 회원가입과 로그인으로 나만의 주문을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
