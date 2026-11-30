import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "목공 작품 포트폴리오",
  description: "직접 만든 가구와 소품을 사진과 함께 올리고, 작품 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 작품을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
