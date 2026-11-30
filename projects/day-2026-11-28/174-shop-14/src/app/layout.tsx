import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "베이킹 재료 상점",
  description: "베이킹 재료와 도구를 판매하고, 회원가입과 로그인으로 나만의 주문을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
