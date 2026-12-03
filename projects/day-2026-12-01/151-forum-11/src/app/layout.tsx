import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수경재배 포럼",
  description: "수경재배 질문과 양액 관리 팁을 나누고, 작물 사진을 파일로 업로드할 수 있다. 회원가입과 로그인으로 나만의 질문을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
