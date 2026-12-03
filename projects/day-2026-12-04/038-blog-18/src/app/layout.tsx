import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "오래된 물건 복원 블로그",
  description: "오래된 물건 복원 과정과 이야기를 블로그에 쓰고, 물건 이름으로 글을 검색할 수 있다. 회원가입과 로그인으로 나만의 복원 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
