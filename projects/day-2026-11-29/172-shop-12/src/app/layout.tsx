import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 프로틴 볼 상점",
  description: "직접 만든 프로틴 볼과 건강 간식을 판매하고, 회원가입과 로그인으로 나만의 주문을 관리할 수 있다. 방문자가 상품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
