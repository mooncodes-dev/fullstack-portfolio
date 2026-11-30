import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "제품 디자인 포트폴리오",
  description: "디자인한 제품과 스케치를 정리하고, 제품 이름으로 작품을 검색할 수 있다. 회원가입과 로그인으로 나만의 작품을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
