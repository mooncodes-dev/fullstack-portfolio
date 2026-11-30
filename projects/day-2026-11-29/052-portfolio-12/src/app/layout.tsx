import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "유리공예가 포트폴리오",
  description: "만든 유리공예품과 색감을 소개하고, 회원가입과 로그인으로 나만의 작품을 관리할 수 있다. 방문자가 작품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
