import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "아날로그 필름 카메라 블로그",
  description: "아날로그 필름 카메라와 사진 이야기를 블로그에 쓰고, 카메라 이름으로 글을 검색할 수 있다. 회원가입과 로그인으로 나만의 촬영 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
