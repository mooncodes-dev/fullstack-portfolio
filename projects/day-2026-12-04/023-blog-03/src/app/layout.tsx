import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "혼자 사는 집밥 블로그",
  description: "혼자 사는 사람의 집밥 메뉴와 요리 이야기를 블로그에 쓰고, 메뉴 이름으로 글을 검색할 수 있다. 회원가입과 로그인으로 나만의 집밥 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
