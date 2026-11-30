import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 철도 여행 취미 소개 페이지",
  description: "타본 철도 노선과 기차 여행을 소개하고, 노선을 추가·수정·삭제할 수 있다. 노선 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
